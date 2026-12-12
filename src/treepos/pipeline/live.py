"""Where a run reads live state: a live-state file, or live GitHub through a credential.

A live-state file is the in-memory GitHub's, and its snapshot is the file's digest. Live GitHub is
read through the GitHub adapter, signed in with the runner object's credential, or with the token a
raw token's form names, which makes the result a preview. Live GitHub is read as the account
signed in as, which comes with it, and written, by apply only, through the same adapter, signed in
with the runner object's credential, never a raw token. A snapshot of live GitHub comes with its
digest, and other repos' files are read through the same credential.

Repos are read for the tree the runner object names, its declared ID.
"""

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol

from treepos.adapters.github_api.opened import GitHub, with_token
from treepos.framework.built import Built
from treepos.framework.run import Run
from treepos.pipeline import credential, memory_github
from treepos.pipeline.credential import read_token
from treepos.pipeline.errors import BootstrapError
from treepos.pipeline.managed import managed_by
from treepos.pipeline.preview import RAW_TOKEN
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
    credential: str  # its form, such as env:GITHUB_TOKEN, or runner; never the token


type LiveSource = LiveStateFile | LiveGitHub


def _none_to_write() -> Mapping[str, Writer[Any]]:
    raise BootstrapError("live state read with a raw token is never written to")


@dataclass(frozen=True)
class Live:
    read: Callable[[Run], Mapping[str, Reader[Any]]]  # its readers, for the tree a run plans
    snapshot: str | None  # the live state's digest, where one is taken
    preview: tuple[str, ...]  # the reasons reading it makes a result a preview
    account: Account | None = None  # the account it's read as, where it's read as one
    # Its writers, which only apply asks for, and only with the runner object's credential.
    write: Callable[[], Mapping[str, Writer[Any]]] = _none_to_write
    # Where other repos' files are read, each named `owner/name`, where it's signed in to GitHub.
    source: Source | None = None


class Opener(Protocol):
    """How a run opens live state: `open_live`, or a test's stand-in."""

    def __call__(
        self,
        source: LiveSource,
        *,
        secrets: Secrets,
        runner: Built | None = None,
    ) -> Live: ...


def open_live(source: LiveSource, *, secrets: Secrets, runner: Built | None = None) -> Live:
    """Readers of `source`'s live state; a `BootstrapError` if it can't be read at all. `runner`
    is the runner object, whose credential the form `runner` signs in with; what either signs in
    with is read from `secrets`. Live GitHub is opened through the GitHub adapter, which signs
    in."""
    match source:
        case LiveStateFile(path=path):
            state = memory_github.from_live_state(path)
            memory = state.github
            return Live(
                lambda run: memory_github.readers(memory, run),
                state.snapshot,
                (),
            )
        case LiveGitHub(credential=credential.RUNNER):
            github = signed_in(runner, secrets)
            return Live(_reads(github), None, (), github.identity, github.writers, github.source)
        case LiveGitHub(credential=form):
            token = read_token(form, secrets=secrets)
            try:
                github = with_token(token.text, token.where)
            except SignInError as error:
                raise BootstrapError(str(error)) from error
            return Live(_reads(github), None, (RAW_TOKEN,), github.identity, source=github.source)


def _reads(github: GitHub) -> Callable[[Run], Mapping[str, Reader[Any]]]:
    """`github`'s readers, for the tree a run plans."""
    return lambda run: github.readers(managed_by(run))
