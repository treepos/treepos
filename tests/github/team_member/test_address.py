"""A team member's address: their team's slug and their account's ID, which tell two apart."""

from treepos.github.team_member.address import address
from treepos.github.team_member.model import TeamMember


def test_a_member_is_addressed_by_their_teams_slug_and_their_account() -> None:
    assert address(TeamMember("devs", 7)) == "devs/7"


def test_their_role_is_no_part_of_it() -> None:
    assert address(TeamMember("devs", 7, "maintainer")) == address(TeamMember("devs", 7))
