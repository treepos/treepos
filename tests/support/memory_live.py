"""Live state that's the in-memory GitHub, opened as live GitHub is, signed in as an account: for
a pipeline test of a run against GitHub, with no HTTP.

Signing in sets the in-memory GitHub's creator to the account, so a team it creates holds the
account, as GitHub's do; signing in again as another account changes it, as another token would.
Only live GitHub is opened this way, and other repos' files are read from `elsewhere`, if given.
"""

from collections.abc import Callable

from treepos.adapters.github_api.api import Account
from treepos.adapters.memory_github.store import MemoryGitHub
from treepos.framework.built import Built
from treepos.pipeline.live import Live, LiveGitHub, LiveSource
from treepos.pipeline.memory_github import plan_reader, readers, writers
from treepos.pipeline.runner_folder import RunnerFolder
from treepos.pipeline.services import Services
from treepos.ports.source import Source


def signed_in_as(
    github: MemoryGitHub, account: Account, *, elsewhere: Source | None = None
) -> Services:
    github.creator = account.id

    def opened(source: LiveSource, *, folder: RunnerFolder, runner: Built | None = None) -> Live:
        assert isinstance(source, LiveGitHub), f"only live GitHub is opened as {account.login}"
        return Live(
            lambda placing: readers(github, placing),
            None,
            (),
            account,
            write=lambda: writers(github),
            source=None if elsewhere is None else _reading(elsewhere),
            plan=plan_reader(github),
        )

    return Services(open_live=opened)


def _reading(source: Source) -> Callable[[str], Source]:
    """`source` for whichever org a run reads other repos in."""
    return lambda owner: source
