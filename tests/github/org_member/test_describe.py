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


def test_making_an_owner_is_add_org_owner_and_unmaking_one_remove_org_owner() -> None:
    seen = {"role": "member", "pending": False}
    up, down = (
        describe(SetRole(7, "owner", expect=seen), "acme"),
        describe(SetRole(7, "member", expect=seen), "acme"),
    )
    assert (up.op, up.target["kind"], down.op, down.target["kind"]) == (
        "add",
        "org_owner",
        "remove",
        "org_owner",
    )
    assert up.preconditions == seen


def test_a_removal_is_remove_org_member_expecting_them_as_seen() -> None:
    described = describe(Remove(7, expect={"role": "member", "pending": True}), "acme")
    assert (described.op, described.target["kind"], described.preconditions) == (
        "remove",
        "org_member",
        {"role": "member", "pending": True},
    )
