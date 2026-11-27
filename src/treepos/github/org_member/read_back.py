"""An org member's operation read back from the plan format, exactly as `describe` writes it.

Whatever else is written, or another org named, is a `PlanError`, so apply never runs an
operation it can't account for.
"""

from collections.abc import Mapping

from treepos.core.json import JSON
from treepos.framework.described import Described
from treepos.framework.plan_error import PlanError
from treepos.github.org_member.describe import OWNER
from treepos.github.org_member.model import ROLES, Role
from treepos.github.org_member.operations import Invite, OrgMemberOperation, Remove, SetRole
from treepos.github.org_member.type_name import TYPE_NAME


def read_back(described: Described, org: str) -> OrgMemberOperation:
    kind, account = _target(described.target, org)
    match (described.op, kind):
        case ("invite", "org_member"):
            if dict(described.preconditions) != {"absent": True}:
                raise PlanError("an invitation expects them absent, and only that")
            _keys("an invitation sets", described.changes, {"role"})
            return Invite(account, _role(described.changes["role"]))
        case ("add" | "remove", "org_owner"):
            role: Role = "owner" if described.op == "add" else "member"
            seen = _seen(described)
            if seen != {"role": "member" if role == "owner" else "owner", "pending": False}:
                raise PlanError(f"{described.op} org_owner expects a member not in that role yet")
            return SetRole(account, role, expect=seen)
        case ("remove", "org_member"):
            return Remove(account, expect=_seen(described))
        case (op, kind):
            raise PlanError(f"{op} on {kind} isn't an operation on an org member")


def _target(target: Mapping[str, JSON], org: str) -> tuple[str, int]:
    kind = target.get("kind")
    if kind not in (TYPE_NAME, OWNER):
        raise PlanError(f"an org member's operation targets a {kind}, not an org member")
    _keys("an org member's operation targets", target, {"kind", "org", "account_id"})
    if target["org"] != org:
        raise PlanError(f"an org member's operation names the org {target['org']}, not {org}")
    account = target["account_id"]
    if isinstance(account, bool) or not isinstance(account, int) or account < 1:
        raise PlanError("an org member's operation names its account by account_id, a number")
    return str(kind), account


def _seen(described: Described) -> dict[str, object]:
    if described.changes:
        raise PlanError("a change to a member names what it expects, and changes nothing else")
    seen = described.preconditions
    _keys("a change to a member expects", seen, {"role", "pending"})
    if not isinstance(seen["pending"], bool):
        raise PlanError("a change to a member expects pending to be true or false")
    return {"role": _role(seen["role"]), "pending": seen["pending"]}


def _role(role: JSON) -> Role:
    for each in ROLES:
        if role == each:
            return each
    raise PlanError(f"an org member's role is one of {', '.join(ROLES)}, not {role!r}")


def _keys(what: str, values: Mapping[str, JSON], expected: set[str]) -> None:
    if set(values) != expected:
        raise PlanError(f"{what} {', '.join(sorted(expected))}, not {', '.join(sorted(values))}")
