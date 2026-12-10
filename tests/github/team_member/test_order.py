"""How a team member's operations are ordered, what they're within, and how they're removed."""

from tests.support.repo import RUN

from treepos.github.team_member.follow import follow
from treepos.github.team_member.model import TeamMember
from treepos.github.team_member.operations import Add, Demote, Remove
from treepos.github.team_member.order import needs, remove, within

ALICE = TeamMember("devs", 7)


def test_someone_is_added_once_their_team_is_there_and_theyre_in_the_org() -> None:
    assert needs(Add("devs", 7)) == (("team", "devs"), ("org_member", "7"))


def test_a_change_waits_for_the_team_where_it_expects_it() -> None:
    assert needs(Demote("devs", 7, expect={})) == (("team", "devs"),)


def test_a_membership_is_within_its_team_and_the_members_org_membership() -> None:
    assert within(ALICE) == (("team", "devs"), ("org_member", "7"))


def test_each_membership_nobody_declares_is_removed_expecting_it_as_seen() -> None:
    lead = TeamMember("ops", 8, "maintainer")
    assert remove((ALICE, lead), RUN) == (
        Remove("devs", 7, expect={"role": "member"}),
        Remove("ops", 8, expect={"role": "maintainer"}),
    )


def test_a_member_follows_their_team_renamed() -> None:
    renames = {"team": {"devs": "developers"}}
    assert follow(ALICE, renames) == TeamMember("developers", 7)
    assert follow(TeamMember("ops", 8), renames) == TeamMember("ops", 8)
