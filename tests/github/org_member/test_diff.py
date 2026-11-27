"""An org member's diff: invited when absent, a role set when it differs, a pending one left."""

from treepos.github.org_member.diff import diff
from treepos.github.org_member.model import OrgMember
from treepos.github.org_member.operations import Invite, SetRole

ALICE = OrgMember(account=7, role="member")


def test_someone_not_in_the_org_is_invited_in_their_role() -> None:
    assert diff(OrgMember(account=7, role="owner"), None) == (Invite(7, "owner"),)


def test_a_member_in_their_role_needs_nothing() -> None:
    assert diff(ALICE, ALICE) == ()


def test_a_member_in_another_role_has_it_set_expecting_the_one_seen() -> None:
    owner = OrgMember(account=7, role="owner")
    assert diff(owner, ALICE) == (SetRole(7, "owner", expect={"role": "member", "pending": False}),)


def test_someone_invited_already_is_left_to_accept() -> None:
    assert diff(ALICE, OrgMember(account=7, role="member", pending=True)) == ()
