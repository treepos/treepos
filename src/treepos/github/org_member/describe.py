"""An org member's operations as the plan format writes them.

Each targets an `org_member`, naming the org and the account by ID: an invitation is `invite`,
expecting them absent; a role change is `update`, setting the role; a removal is `remove`. A
change expects them as its plan saw them.
"""

from collections.abc import Mapping

from treepos.core.json import JSON
from treepos.framework.described import Described
from treepos.github.org_member.operations import Invite, OrgMemberOperation, Remove, SetRole
from treepos.github.type_names import ORG_MEMBER as TYPE_NAME


def describe(operation: OrgMemberOperation, org: str) -> Described:
    match operation:
        case Invite(account=account, role=role):
            return Described("invite", _target(org, account), {"absent": True}, {"role": role})
        case SetRole(account=account, role=role, expect=expect):
            return Described("update", _target(org, account), _seen(expect), {"role": role})
        case Remove(account=account, expect=expect):
            return Described("remove", _target(org, account), _seen(expect), {})


def _target(org: str, account: int) -> dict[str, JSON]:
    return {"kind": TYPE_NAME, "org": org, "account_id": account}


def _seen(expect: Mapping[str, object]) -> dict[str, JSON]:
    role, pending = expect.get("role"), expect.get("pending")
    if not isinstance(role, str) or not isinstance(pending, bool):
        raise TypeError(f"a change to a member expects its role and pending, not {dict(expect)}")
    return {"role": role, "pending": pending}
