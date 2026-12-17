"""An org member operation's precondition, checked against the org's members before apply writes."""

from treepos.github.org_member.diff import seen
from treepos.github.org_member.model import OrgMember
from treepos.github.org_member.operations import Invite, Remove, SetRole
from treepos.github.org_member.precondition import unmet

LIVE = {"7": OrgMember(account=7, role="member")}


def test_an_invitation_needs_them_not_in_the_org_or_invited() -> None:
    assert unmet(Invite(8, "member"), LIVE) is None
    assert unmet(Invite(7, "member"), LIVE) == "account 7 is a member, or invited, already"


def test_a_change_needs_them_as_seen() -> None:
    as_seen = seen(LIVE["7"])
    assert unmet(SetRole(7, "owner", expect=as_seen), LIVE) is None
    assert unmet(Remove(7, expect=as_seen | {"role": "owner"}), LIVE) == (
        "account 7's role is member now, not owner"
    )
    assert unmet(Remove(9, expect=as_seen), LIVE) == "account 9 isn't a member, or invited, now"
