"""An org member's operations in a plan: an invitation provides the member; removals are plain."""

from tests.support.repo import RUN

from treepos.github.org_member.model import OrgMember
from treepos.github.org_member.operations import Invite, Remove, SetRole
from treepos.github.org_member.order import provides, remove


def test_an_invitation_provides_the_member_others_wait_for() -> None:
    assert provides(Invite(7, "member")) == (("org_member", "7"),)
    assert provides(SetRole(7, "owner", expect={})) == ()


def test_each_member_nobody_declares_is_removed_expecting_them_as_seen() -> None:
    pending = OrgMember(account=8, role="member", pending=True)
    assert remove([OrgMember(account=7, role="owner"), pending], RUN) == (
        Remove(7, expect={"role": "owner", "pending": False}),
        Remove(8, expect={"role": "member", "pending": True}),
    )
