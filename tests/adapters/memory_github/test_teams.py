"""The in-memory GitHub's teams, against the teams contract."""

from collections.abc import Iterable

from tests.contracts.teams import ORG, TeamsContract

from treepos.adapters.memory_github.store import MemoryGitHub
from treepos.adapters.memory_github.team_members import TeamMembersReader
from treepos.adapters.memory_github.teams import TeamsReader, TeamsWriter
from treepos.github.team.model import Team
from treepos.github.team.operations import CreateTeam, TeamOperation
from treepos.github.team_member.model import TeamMember
from treepos.ports.github import Reader, Writer


class TestMemoryTeams(TeamsContract):
    def make(self, teams: Iterable[Team]) -> tuple[Reader[Team], Writer[TeamOperation]]:
        github = MemoryGitHub(orgs=[ORG])
        writer = TeamsWriter(github)
        github.seed_teams(ORG, teams)
        return TeamsReader(github), writer


def test_a_team_created_as_an_account_has_that_account_as_its_maintainer_as_on_github() -> None:
    github = MemoryGitHub(orgs=[ORG], creator=7)
    TeamsWriter(github).run(ORG, CreateTeam(Team(name="devs", privacy="closed")))
    assert TeamMembersReader(github).read(ORG) == {"devs/7": TeamMember("devs", 7, "maintainer")}


def test_a_team_created_as_no_account_has_no_one_in_it() -> None:
    github = MemoryGitHub(orgs=[ORG])
    TeamsWriter(github).run(ORG, CreateTeam(Team(name="devs", privacy="closed")))
    assert TeamMembersReader(github).read(ORG) == {}
