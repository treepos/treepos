"""Live state that's the in-memory GitHub, opened as live GitHub is, signed in as an account: for
a pipeline test of a run against GitHub, with no HTTP.

Signing in sets the in-memory GitHub's creator to the account, so a team it creates holds the
account, as GitHub's do; signing in again as another account changes it, as another token would.
Only live GitHub is opened this way, other repos' files are read from `elsewhere`, if given, and
what signing in found is `findings`, if given.
"""

from treepos.adapters.memory_github.store import MemoryGitHub
from treepos.adapters.memory_github.tables import writers
from treepos.core.findings import Finding
from treepos.pipeline.memory_github import readers
from treepos.pipeline.services import Services
from treepos.pipeline.sign_in.live import Live, LiveGitHub, LiveSource
from treepos.ports.secrets import Secrets
from treepos.ports.sign_in import Account
from treepos.ports.source import Source


def signed_in_as(
    github: MemoryGitHub,
    account: Account,
    *,
    elsewhere: Source | None = None,
    findings: tuple[Finding, ...] = (),
) -> Services:
    github.creator = account.id

    def opened(
        source: LiveSource,
        *,
        secrets: Secrets,
    ) -> Live:
        assert isinstance(source, LiveGitHub), f"only live GitHub is opened as {account.login}"
        return Live(
            lambda run: readers(github, run),
            lambda: writers(github),
            None,
            (),
            account,
            source=elsewhere,
            findings=findings,
        )

    return Services(open_live=opened)
