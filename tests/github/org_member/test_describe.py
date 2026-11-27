"""An org member's operations as the plan format writes them."""

from treepos.github.org_member.describe import describe
from treepos.github.org_member.operations import Invite, Remove, SetRole


def test_an_invitation_is_invite_org_member_expecting_them_absent() -> None:
    described = describe(Invite(7, "owner"), "acme")
    assert (described.op, described.target) == (
        "invite",
        {"kind": "org_member", "org": "acme", "account_id": 7},
    )
    assert (described.preconditions, described.changes) == ({"absent": True}, {"role": "owner"})


def test_a_role_change_is_an_update_of_the_org_member_setting_the_role() -> None:
    seen = {"role": "member", "pending": False}
    described = describe(SetRole(7, "owner", expect=seen), "acme")
    assert (described.op, described.target, described.preconditions, described.changes) == (
        "update",
        {"kind": "org_member", "org": "acme", "account_id": 7},
        seen,
        {"role": "owner"},
    )


def test_a_removal_is_remove_org_member_expecting_them_as_seen() -> None:
    described = describe(Remove(7, expect={"role": "member", "pending": True}), "acme")
    assert (described.op, described.target["kind"], described.preconditions) == (
        "remove",
        "org_member",
        {"role": "member", "pending": True},
    )
