"""What GitHub makes by itself beside a team operation: a team's creator becomes its maintainer."""

from treepos.github.org_member.model import OrgMember
from treepos.github.org_member.type_name import TYPE_NAME as ORG_MEMBER
from treepos.github.team.alongside import alongside
from treepos.github.team.model import Team
from treepos.github.team.operations import CreateTeam, DeleteTeam
from treepos.github.team_member.model import TeamMember
from treepos.github.team_member.type_name import TYPE_NAME as TEAM_MEMBER

CREATED = CreateTeam(Team(name="Platform Eng", privacy="closed"))
MEMBERS = {ORG_MEMBER: {"7": OrgMember(7, "member"), "8": OrgMember(8, "owner")}}


def test_the_account_that_creates_a_team_is_made_its_maintainer() -> None:
    made = TeamMember("platform-eng", 7, "maintainer")
    assert alongside(CREATED, 7, MEMBERS) == ((TEAM_MEMBER, made),)


def test_an_owner_that_creates_one_is_made_the_plain_member_owners_are_read_as() -> None:
    assert alongside(CREATED, 8, MEMBERS) == ((TEAM_MEMBER, TeamMember("platform-eng", 8)),)


def test_no_other_operation_makes_anything() -> None:
    deleted = DeleteTeam("devs", expect={"id": 1, "name": "devs", "privacy": "closed"})
    assert alongside(deleted, 7, MEMBERS) == ()
