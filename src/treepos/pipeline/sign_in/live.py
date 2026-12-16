"""Where a run reads live state: a live-state file, or live GitHub through a credential.

A live-state file is the in-memory GitHub's, and its snapshot is the file's digest. Live GitHub is
read through the GitHub adapter, signed in with the credential the run's settings give: the
runner's, or a raw token, which makes the result a preview. It's read as the account signed in as,
which comes with it, and written through the same adapter, by apply only, which opens it only with
the runner's credential. Other repos' files are read through the same credential.

Repos are read for the tree the run's settings name, by its ID.
"""

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol

from treepos.adapters.github_api.opened import GitHub, with_token
from treepos.adapters.memory_github.tables import writers
from treepos.core.findings import Finding
from treepos.framework.run import Run
from treepos.pipeline import memory_github
from treepos.pipeline.errors import BootstrapError
from treepos.pipeline.managed import as_read, managed_by
from treepos.pipeline.preview import RAW_TOKEN
from treepos.pipeline.sign_in.credential import RawToken, RunnerCredential, read_token
from treepos.pipeline.sign_in.key_findings import key_findings
from treepos.pipeline.sign_in.runner_credential import signed_in
from treepos.ports.github import Reader, Writer
from treepos.ports.secrets import Secrets
from treepos.ports.sign_in import Account, SignInError
from treepos.ports.source import Source


@dataclass(frozen=True)
class LiveStateFile:
    path: Path


@dataclass(frozen=True)
class LiveGitHub:
    credential: RunnerCredential | RawToken  # what it signs in with


type LiveSource = LiveStateFile | LiveGitHub


@dataclass(frozen=True)
class Live:
    read: Callable[[Run], Mapping[str, Reader[Any]]]  # its readers, for the tree a run plans
    # Its writers, which only apply asks for, only with the runner's credential.
    write: Callable[[], Mapping[str, Writer[Any]]]
    snapshot: str | None  # the live state's digest, where one is taken
    preview: tuple[str, ...]  # the reasons reading it makes a result a preview
    account: Account | None = None  # the account it's read as, where it's read as one
    # Where other repos' files are read, each named `owner/name`, where it's signed in to GitHub.
    source: Source | None = None
    # What signing in found, about the root: which of the runner's credential's keys signed in.
    findings: tuple[Finding, ...] = ()


class Opener(Protocol):
    """How a run opens live state: `open_live`, or a test's stand-in."""

    def __call__(
        self,
        source: LiveSource,
        *,
        secrets: Secrets,
    ) -> Live: ...


def open_live(source: LiveSource, *, secrets: Secrets) -> Live:
    """Readers of `source`'s live state; a `BootstrapError` if it can't be read at all. What
    either credential signs in with is read from `secrets`, as the run's settings say, and nothing
    else: no file of the tree. Live GitHub is opened through the GitHub adapter, which signs in."""
    match source:
        case LiveStateFile(path=path):
            state = memory_github.from_live_state(path)
            memory = state.github
            return Live(
                lambda run: memory_github.readers(memory, run),
                lambda: writers(memory),
                state.snapshot,
                (),
            )
        case LiveGitHub(credential=credential):
            return _github(credential, secrets)


def _github(credential: RunnerCredential | RawToken, secrets: Secrets) -> Live:
    """Live GitHub, signed in with `credential`, the runner's or a raw token."""
    match credential:
        case RunnerCredential():
            github = signed_in(credential, secrets)
            found = key_findings(github.key, len(credential.keys))
            return Live(
                _reads(github), github.writers, None, (), github.identity, github.source, found
            )
        case _:
            token = read_token(credential, secrets=secrets)
            try:
                github = with_token(token.text, token.where)
            except SignInError as error:
                raise BootstrapError(str(error)) from error
            reads, writes = _reads(github), github.writers
            return Live(reads, writes, None, (RAW_TOKEN,), github.identity, github.source)


def _reads(github: GitHub) -> Callable[[Run], Mapping[str, Reader[Any]]]:
    """`github`'s readers, for the tree a run plans."""
    return lambda run: as_read(github.readers(managed_by(run)))
