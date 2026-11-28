"""The GitHub adapter against a sandbox org: the teams contract, as GitHub itself keeps it.

It runs only when `TREEPOS_SANDBOX_ORG` names an org whose teams it may delete and make, and
`TREEPOS_SANDBOX_TOKEN` holds a token that may administer them. Each test starts by deleting every
team in the org, children first, and waiting until GitHub lists none, so it refuses an org without
`sandbox` in its name, which a mistyped name of a real org won't have. It's marked `sandbox`, and
skipped wherever they're unset, CI included.

The org members contract isn't run here yet: it needs test accounts the sandbox may invite and
remove, and that accept their invitations, which the sandbox doesn't have yet.
"""

import os
import time
from collections.abc import Callable, Iterable

import pytest
from tests.contracts.teams import TeamsContract

from treepos.adapters.github_api.api import ApiError, TeamData
from treepos.adapters.github_api.githubkit_api import GithubkitApi, client
from treepos.adapters.github_api.teams import TeamsReader, TeamsWriter
from treepos.github.team.model import Team
from treepos.github.team.operations import CreateTeam, TeamOperation
from treepos.ports.github import Reader, Writer

ORG = os.environ.get("TREEPOS_SANDBOX_ORG")
TOKEN = os.environ.get("TREEPOS_SANDBOX_TOKEN")
CLEARED_WITHIN = 30  # seconds GitHub is given to stop listing the teams a test deleted

pytestmark = [
    pytest.mark.sandbox,
    pytest.mark.skipif(not (ORG and TOKEN), reason="no sandbox org: set TREEPOS_SANDBOX_*"),
]


def clear(api: GithubkitApi, org: str) -> None:
    """Every team in `org` deleted, as GitHub lists them, so an org the reader refuses, such as two
    teams treepos would know as one, is cleared too: children first, since GitHub may still be
    deleting a parent's children after it answers, and then waited for until none is listed."""
    teams = api.teams(org)
    names = {team.name: team for team in teams}
    depth = {team.slug: _depth(team, names) for team in teams}
    for team in sorted(teams, key=lambda team: depth[team.slug], reverse=True):
        try:
            api.delete_team(org, team.slug)
        except ApiError as error:
            if error.status != 404:  # anything but one already gone with its parent
                raise
    deadline = time.monotonic() + CLEARED_WITHIN
    while api.teams(org):
        if time.monotonic() > deadline:
            raise AssertionError(
                f"{org}'s teams are still listed {CLEARED_WITHIN}s after they were deleted"
            )
        time.sleep(1)


def _depth(team: TeamData, names: dict[str, TeamData]) -> int:
    seen: set[str] = set()
    while team.parent is not None and team.parent in names and team.name not in seen:
        seen.add(team.name)
        team = names[team.parent]
    return len(seen)


class TestSandboxTeams(TeamsContract):
    org = ORG or "unset"

    def eventually[T](self, read: Callable[[], T], holds: Callable[[T], bool]) -> T:
        """`read` again until what it gives holds, or `CLEARED_WITHIN` has passed."""
        deadline = time.monotonic() + CLEARED_WITHIN
        while not holds(found := read()) and time.monotonic() < deadline:
            time.sleep(1)
        return found

    def make(self, teams: Iterable[Team]) -> tuple[Reader[Team], Writer[TeamOperation]]:
        assert "sandbox" in self.org.lower(), f"{self.org} isn't named as a sandbox: refusing"
        api = GithubkitApi(client(TOKEN or ""))
        reader, writer = TeamsReader(api), TeamsWriter(api)
        clear(api, self.org)
        for team in teams:
            writer.run(self.org, CreateTeam(team))
        return reader, writer
