"""A team member's diff: added when absent, a maintainer made a plain member."""

from treepos.github.team_member.diff import diff
from treepos.github.team_member.model import TeamMember
from treepos.github.team_member.operations import Add, Demote

ALICE = TeamMember("devs", 7)


def test_someone_not_in_the_team_is_added() -> None:
    assert diff(ALICE, None) == (Add("devs", 7),)


def test_a_member_needs_nothing() -> None:
    assert diff(ALICE, ALICE) == ()


def test_a_maintainer_is_made_a_plain_member_expecting_them_a_maintainer() -> None:
    live = TeamMember("devs", 7, "maintainer")
    assert diff(ALICE, live) == (Demote("devs", 7, expect={"role": "maintainer"}),)
