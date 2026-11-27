"""An org member's operations as the plan format writes them.

An invitation is `invite_org_member`, expecting them absent; making an owner is `add_org_owner`,
and unmaking one `remove_org_owner`; a removal is `remove_org_member`. Each names the org and the
account by ID, and a change expects them as its plan saw them.
"""

from collections.abc import Mapping

from treepos.core.json import JSON
from treepos.framework.described import Described
from treepos.github.org_member.operations import Invite, OrgMemberOperation, Remove, SetRole
from treepos.github.org_member.type_name import TYPE_NAME

OWNER = "org_owner"  # the target kind a role change names


def describe(operation: OrgMemberOperation, org: str) -> Described:
    match operation:
        case Invite(account=account, role=role):
            return Described("invite", _target(org, account), {"absent": True}, {"role": role})
        case SetRole(account=account, role=role, expect=expect):
            op = "add" if role == "owner" else "remove"
            return Described(op, _target(org, account, OWNER), _seen(expect), {})
        case Remove(account=account, expect=expect):
            return Described("remove", _target(org, account), _seen(expect), {})


def _target(org: str, account: int, kind: str = TYPE_NAME) -> dict[str, JSON]:
    return {"kind": kind, "org": org, "account_id": account}


def _seen(expect: Mapping[str, object]) -> dict[str, JSON]:
    role, pending = expect.get("role"), expect.get("pending")
    if not isinstance(role, str) or not isinstance(pending, bool):
        raise TypeError(f"a change to a member expects its role and pending, not {dict(expect)}")
    return {"role": role, "pending": pending}
