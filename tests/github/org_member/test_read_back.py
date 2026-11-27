"""An org member's operation read back from the plan format, exactly as `describe` writes it."""

import pytest
from hypothesis import given
from hypothesis import strategies as st

from treepos.framework.described import Described
from treepos.framework.plan_error import PlanError
from treepos.github.org_member.describe import describe
from treepos.github.org_member.model import ROLES as ROLE_NAMES
from treepos.github.org_member.model import Role
from treepos.github.org_member.operations import Invite, OrgMemberOperation, Remove, SetRole
from treepos.github.org_member.read_back import read_back

ACCOUNTS = st.integers(1, 10**9)
ROLES = st.sampled_from(ROLE_NAMES)
SEEN = st.fixed_dictionaries({"role": ROLES, "pending": st.booleans()})


def _set_role(account: int, role: Role) -> SetRole:
    """A role change as `diff` plans one: to a member, accepted, in the other role."""
    other = "member" if role == "owner" else "owner"
    return SetRole(account, role, expect={"role": other, "pending": False})


def _remove(account: int, seen: dict[str, object]) -> Remove:
    return Remove(account, expect=seen)


OPERATIONS: st.SearchStrategy[OrgMemberOperation] = st.one_of(
    st.builds(Invite, ACCOUNTS, ROLES),
    st.builds(_set_role, ACCOUNTS, ROLES),
    st.builds(_remove, ACCOUNTS, SEEN),
)
MEMBER = {"kind": "org_member", "org": "acme", "account_id": 7}


@given(OPERATIONS)
def test_an_operation_reads_back_as_it_was_described(operation: OrgMemberOperation) -> None:
    assert read_back(describe(operation, "acme"), "acme") == operation


@pytest.mark.parametrize(
    ("described", "says"),
    [
        (
            Described(
                "invite",
                {"kind": "org_member", "org": "other", "account_id": 7},
                {"absent": True},
                {"role": "member"},
            ),
            "other",
        ),
        (
            Described(
                "invite",
                {"kind": "org_member", "org": "acme", "account_id": True},
                {"absent": True},
                {"role": "member"},
            ),
            "account_id",
        ),
        (
            Described(
                "invite",
                {"kind": "org_member", "org": "acme", "account_id": 7},
                {"absent": True},
                {"role": "admin"},
            ),
            "role",
        ),
        (
            Described("remove", {"kind": "org_member", "org": "acme", "account_id": 7}, {}, {}),
            "pending",
        ),
        (
            Described("rename", {"kind": "org_member", "org": "acme", "account_id": 7}, {}, {}),
            "rename",
        ),
        (
            Described("update", MEMBER, {"role": "owner", "pending": False}, {"role": "owner"}),
            "other role",
        ),
        (
            Described(
                "update",
                MEMBER,
                {"role": "owner", "pending": False},
                {"role": "member", "pending": True},
            ),
            "sets role",
        ),
        (
            Described("update", MEMBER, {"role": "member", "pending": True}, {"role": "owner"}),
            "accepted",
        ),
        (
            Described("remove", MEMBER, {"role": "member", "pending": False}, {"role": "owner"}),
            "changes nothing",
        ),
        (
            Described(
                "update",
                {**MEMBER, "kind": "org_owner"},
                {"role": "member", "pending": False},
                {"role": "owner"},
            ),
            "targets a org_owner",
        ),
        (Described("invite", MEMBER, {"absent": 1}, {"role": "member"}), "absent"),
    ],
    ids=[
        "another org",
        "an id that's no number",
        "a role GitHub has no",
        "partial preconditions",
        "an op",
        "an owner made an owner",
        "more than the role set",
        "someone only invited made an owner",
        "a removal that changes something",
        "another kind",
        "absent as a number",
    ],
)
def test_what_isnt_an_org_member_operation_in_the_org_is_refused(
    described: Described, says: str
) -> None:
    with pytest.raises(PlanError, match=says):
        read_back(described, "acme")
