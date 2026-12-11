"""The in-memory GitHub's team members, against the team members contract, and with the org
members GitHub keeps them by."""

from collections.abc import Iterable

from tests.contracts.team_members import ORG, TeamMembersContract

from treepos.adapters.memory_github.org_members import OrgMembersReader, OrgMembersWriter
from treepos.adapters.memory_github.store import MemoryGitHub
from treepos.adapters.memory_github.team_members import TeamMembersReader, TeamMembersWriter
from treepos.github.org_member.model import OrgMember
from treepos.github.org_member.operations import Invite
from treepos.github.team.model import Team
from treepos.github.team_member.model import TeamMember
from treepos.github.team_member.operations import Add, TeamMemberOperation
from treepos.ports.github import Reader, Writer


def github_of(
    teams: Iterable[Team], members: Iterable[OrgMember], in_teams: Iterable[TeamMember]
) -> MemoryGitHub:
    github = MemoryGitHub(orgs=[ORG])
    github.seed_teams(ORG, teams)
    github.seed_members(ORG, members)
    github.seed_team_members(ORG, in_teams)
    return github


class TestMemoryTeamMembers(TeamMembersContract):
    def make(
        self, teams: Iterable[Team], members: Iterable[OrgMember], in_teams: Iterable[TeamMember]
    ) -> tuple[Reader[TeamMember], Writer[TeamMemberOperation]]:
        github = github_of(teams, members, in_teams)
        return TeamMembersReader(github), TeamMembersWriter(github)


DEVS = Team(name="devs", privacy="secret")


def test_someone_not_in_the_org_added_to_a_team_is_invited_to_the_org() -> None:
    github = github_of((DEVS,), (), ())
    TeamMembersWriter(github).run(ORG, Add("devs", 9))
    assert OrgMembersReader(github).read(ORG) == {"9": OrgMember(9, "member", pending=True)}
    assert set(TeamMembersReader(github).read(ORG)) == {"devs/9"}


def test_someone_only_invited_to_the_org_is_in_the_team_as_github_has_them_pending() -> None:
    github = github_of((DEVS,), (), ())
    OrgMembersWriter(github).run(ORG, Invite(9, "member"))
    TeamMembersWriter(github).run(ORG, Add("devs", 9))
    assert set(TeamMembersReader(github).read(ORG)) == {"devs/9"}
