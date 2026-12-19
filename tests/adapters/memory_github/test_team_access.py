"""The in-memory GitHub's teams' access to repos, against the team access contract, and what it
keeps of a renamed or deleted repo or team."""

from collections.abc import Iterable
from dataclasses import replace

from tests.contracts.repos import VALUES, tree_manages
from tests.contracts.team_access import MANAGED, ORG, UNMANAGED, TeamAccessContract

from treepos.adapters.memory_github.store import MemoryGitHub
from treepos.adapters.memory_github.team_access import TeamAccessReader, TeamAccessWriter
from treepos.github.repository.model import Repo
from treepos.github.team.model import Team
from treepos.github.team_access.model import TeamAccess
from treepos.github.team_access.operations import TeamAccessOperation
from treepos.ports.github import Reader, Writer


def _github(teams: Iterable[Team], granted: Iterable[TeamAccess]) -> MemoryGitHub:
    github = MemoryGitHub(orgs=[ORG])
    github.seed_repos(
        ORG, [Repo(MANAGED, "private", properties=VALUES), Repo(UNMANAGED, "private")]
    )
    github.seed_teams(ORG, teams)
    github.seed_team_access(ORG, granted)
    return github


class TestMemoryTeamAccess(TeamAccessContract):
    def make(
        self, teams: Iterable[Team], granted: Iterable[TeamAccess]
    ) -> tuple[Reader[TeamAccess], Writer[TeamAccessOperation]]:
        github = _github(teams, granted)
        return TeamAccessReader(github, tree_manages), TeamAccessWriter(github)


DEVS = Team("devs", "closed")
WRITE = TeamAccess(MANAGED, "devs", "write")


def test_a_teams_access_stays_with_its_renamed_repo_and_team() -> None:
    github = _github([DEVS], [WRITE])
    [repo_id] = [i for i, r in github.repos(ORG).items() if r.name == MANAGED]
    github.repos(ORG)[repo_id] = replace(github.repos(ORG)[repo_id], name="gateway")
    github.teams(ORG)["engineers"] = replace(github.teams(ORG).pop("devs"), name="engineers")
    assert github.held_team_access(ORG) == [TeamAccess("gateway", "engineers", "write")]


def test_a_deleted_teams_access_goes_with_it() -> None:
    github = _github([DEVS], [WRITE])
    del github.teams(ORG)["devs"]
    assert TeamAccessReader(github, tree_manages).read(ORG) == {}


def test_a_deleted_repos_access_goes_with_it() -> None:
    github = _github([DEVS], [WRITE])
    [repo_id] = [i for i, r in github.repos(ORG).items() if r.name == MANAGED]
    del github.repos(ORG)[repo_id]
    assert github.held_team_access(ORG) == []
