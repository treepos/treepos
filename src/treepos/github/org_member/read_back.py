"""An org member's operation read back from the plan format, exactly as `describe` writes it.

Whatever else is written, or another org named, is a `PlanError`, so apply never runs an
operation it can't account for.
"""

from collections.abc import Mapping

from treepos.core.json import JSON
from treepos.framework.described import Described
from treepos.framework.plan_error import PlanError
from treepos.github.org_member.model import ROLES, Role
from treepos.github.org_member.operations import Invite, OrgMemberOperation, Remove, SetRole
from treepos.github.type_names import ORG_MEMBER as TYPE_NAME


def read_back(described: Described, org: str) -> OrgMemberOperation:
    account = _target(described.target, org)
    match described.op:
        case "invite":
            if (
                set(described.preconditions) != {"absent"}
                or described.preconditions["absent"] is not True
            ):
                raise PlanError("an invitation expects them absent, and only that")
            return Invite(account, _role_set(described))
        case "update":
            role, seen = _role_set(described), _seen(described)
            if seen != {"role": _other(role), "pending": False}:
                raise PlanError("a role change expects a member, accepted, in the other role")
            return SetRole(account, role, expect=seen)
        case "remove":
            if described.changes:
                raise PlanError("a removal changes nothing")
            return Remove(account, expect=_seen(described))
        case op:
            raise PlanError(f"{op} isn't an operation on an org member")


def _target(target: Mapping[str, JSON], org: str) -> int:
    kind = target.get("kind")
    if kind != TYPE_NAME:
        raise PlanError(f"an org member's operation targets a {kind}, not an org member")
    _keys("an org member's operation targets", target, {"kind", "org", "account_id"})
    if target["org"] != org:
        raise PlanError(f"an org member's operation names the org {target['org']}, not {org}")
    account = target["account_id"]
    if isinstance(account, bool) or not isinstance(account, int) or account < 1:
        raise PlanError("an org member's operation names its account by account_id, a number")
    return account


def _role_set(described: Described) -> Role:
    _keys("an invitation or a role change sets", described.changes, {"role"})
    return _role(described.changes["role"])


def _seen(described: Described) -> dict[str, object]:
    seen = described.preconditions
    _keys("a change to a member expects", seen, {"role", "pending"})
    if not isinstance(seen["pending"], bool):
        raise PlanError("a change to a member expects pending to be true or false")
    return {"role": _role(seen["role"]), "pending": seen["pending"]}


def _other(role: Role) -> Role:
    return "member" if role == "owner" else "owner"


def _role(role: JSON) -> Role:
    for each in ROLES:
        if role == each:
            return each
    raise PlanError(f"an org member's role is one of {', '.join(ROLES)}, not {role!r}")


def _keys(what: str, values: Mapping[str, JSON], expected: set[str]) -> None:
    if set(values) != expected:
        raise PlanError(f"{what} {', '.join(sorted(expected))}, not {', '.join(sorted(values))}")
