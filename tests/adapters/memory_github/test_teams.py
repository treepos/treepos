"""The in-memory GitHub's teams, against the teams contract."""

from collections.abc import Iterable

import pytest
from tests.contracts.teams import ORG, TeamsContract

from treepos.adapters.memory_github.store import MemoryGitHub
from treepos.adapters.memory_github.team_members import TeamMembersReader
from treepos.adapters.memory_github.teams import TeamsReader, TeamsWriter
from treepos.github.org_member.model import OrgMember
from treepos.github.team.model import Team
from treepos.github.team.operations import CreateTeam, DeleteTeam, TeamOperation, UpdateTeam
from treepos.github.team_member.model import TeamMember
from treepos.ports.github import Reader, Writer, WriteRefused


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


def test_a_team_created_as_an_org_owner_holds_them_as_its_maintainer_listed_as_an_owner() -> None:
    github = MemoryGitHub(orgs=[ORG], creator=7)
    github.seed_members(ORG, [OrgMember(7, "owner")])
    TeamsWriter(github).run(ORG, CreateTeam(Team(name="devs", privacy="closed")))
    assert github.held_team_members(ORG) == [TeamMember("devs", 7, "maintainer")]
    assert TeamMembersReader(github).read(ORG) == {
        "devs/7": TeamMember("devs", 7, "maintainer", org_owner=True)
    }


def test_a_team_created_as_no_account_has_no_one_in_it() -> None:
    github = MemoryGitHub(orgs=[ORG])
    TeamsWriter(github).run(ORG, CreateTeam(Team(name="devs", privacy="closed")))
    assert TeamMembersReader(github).read(ORG) == {}


ENGINEERING = Team("Engineering", "closed")
DEVS = Team("devs", "closed", "engineering")


@pytest.mark.parametrize(
    ("held", "operation", "says"),
    [
        (
            [Team("Devs", "secret")],
            CreateTeam(Team("devs", "secret")),
            "a team named Devs already has the slug devs",
        ),
        ([], CreateTeam(DEVS), "there's no parent team engineering"),
        (
            [ENGINEERING],
            CreateTeam(Team("devs", "secret", "engineering")),
            "devs has a parent or a child, so it can't be secret",
        ),
        (
            [ENGINEERING, DEVS],
            UpdateTeam("engineering", changes={"parent": "devs"}, expect={}),
            "the parent team can't be Engineering or a child of it",
        ),
        (
            [ENGINEERING],
            UpdateTeam("engineering", changes={"id": 99}, expect={}),
            "a team's id can't be changed",
        ),
    ],
    ids=["slug taken", "no parent", "nested secret", "parent cycle", "an id"],
)
def test_a_team_write_the_store_refuses_says_why(
    held: list[Team], operation: TeamOperation, says: str
) -> None:
    github = MemoryGitHub(orgs=[ORG])
    github.seed_teams(ORG, held)
    with pytest.raises(WriteRefused, match=says):
        TeamsWriter(github).run(ORG, operation)


def test_a_write_to_an_org_there_is_none_of_says_so() -> None:
    with pytest.raises(WriteRefused, match="no org no-such-org"):
        TeamsWriter(MemoryGitHub(orgs=[ORG])).run("no-such-org", CreateTeam(ENGINEERING))


def test_changing_or_deleting_a_team_there_is_none_of_says_which() -> None:
    with pytest.raises(WriteRefused, match="there's no team devs"):
        TeamsWriter(MemoryGitHub(orgs=[ORG])).run(
            ORG, UpdateTeam("devs", changes={"privacy": "closed"}, expect={})
        )


def with_alice_in_devs() -> MemoryGitHub:
    """The org with alice in the team devs."""
    github = MemoryGitHub(orgs=[ORG])
    github.seed_teams(ORG, [Team(name="devs", privacy="secret")])
    github.seed_members(ORG, [OrgMember(7, "member")])
    github.seed_team_members(ORG, [TeamMember("devs", 7)])
    return github


def test_a_team_renamed_keeps_its_members() -> None:
    github = with_alice_in_devs()
    TeamsWriter(github).run(ORG, UpdateTeam("devs", changes={"name": "Developers"}, expect={}))
    assert TeamMembersReader(github).read(ORG) == {"developers/7": TeamMember("developers", 7)}


def test_a_team_deleted_takes_its_members_and_one_made_again_has_none() -> None:
    github = with_alice_in_devs()
    TeamsWriter(github).run(ORG, DeleteTeam("devs", expect={}))
    TeamsWriter(github).run(ORG, CreateTeam(Team(name="devs", privacy="secret")))
    assert TeamMembersReader(github).read(ORG) == {}
