"""A team member operation's precondition, against the team members by address."""

from treepos.github.team_member.model import TeamMember
from treepos.github.team_member.operations import Add, Demote, Remove
from treepos.github.team_member.precondition import unmet

LIVE = {"devs/7": TeamMember("devs", 7, "maintainer")}


def test_someone_is_added_only_if_theyre_not_in_the_team() -> None:
    assert unmet(Add("ops", 7), LIVE) is None
    assert unmet(Add("devs", 7), LIVE) == "account 7 is in team devs already"


def test_a_change_needs_them_in_the_team_as_seen() -> None:
    demote = Demote("devs", 7, expect={"role": "maintainer"})
    assert unmet(demote, LIVE) is None
    assert unmet(demote, {}) == "account 7 isn't in team devs now"
    stale = Remove("devs", 7, expect={"role": "member"})
    assert unmet(stale, LIVE) == "account 7's role in team devs is maintainer now, not member"
