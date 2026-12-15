"""A team member's operation read back from the plan format, exactly as `describe` writes it.

Whatever else is written, or another org named, is a `PlanError`, so apply never runs an
operation it can't account for.
"""

from collections.abc import Mapping

from treepos.core.json import JSON
from treepos.framework.described import Described
from treepos.framework.plan_error import PlanError
from treepos.github.team_member.model import MAINTAINER, MEMBER, ROLES, Role
from treepos.github.team_member.operations import Add, Demote, Remove, TeamMemberOperation
from treepos.github.type_names import TEAM_MEMBER as TYPE_NAME


def read_back(described: Described, org: str) -> TeamMemberOperation:
    team, account = _target(described.target, org)
    match described.op:
        case "add":
            absent = described.preconditions
            if set(absent) != {"absent"} or absent["absent"] is not True or described.changes:
                raise PlanError("adding a team member expects them absent, and changes nothing")
            return Add(team, account)
        case "update":
            if dict(described.changes) != {"role": MEMBER}:
                raise PlanError("a team member's update makes them a plain member, and only that")
            if _role(described) != MAINTAINER:
                raise PlanError("a team member's update expects a maintainer")
            return Demote(team, account, expect={"role": MAINTAINER})
        case "remove":
            if described.changes:
                raise PlanError("a removal changes nothing")
            return Remove(team, account, expect={"role": _role(described)})
        case op:
            raise PlanError(f"{op} isn't an operation on a team member")


def _target(target: Mapping[str, JSON], org: str) -> tuple[str, int]:
    kind = target.get("kind")
    if kind != TYPE_NAME:
        raise PlanError(f"a team member's operation targets a {kind}, not a team member")
    _keys("a team member's operation targets", target, {"kind", "org", "team", "account_id"})
    if target["org"] != org:
        raise PlanError(f"a team member's operation names the org {target['org']}, not {org}")
    team, account = target["team"], target["account_id"]
    if not isinstance(team, str) or not team:
        raise PlanError("a team member's operation names its team by slug")
    if isinstance(account, bool) or not isinstance(account, int) or account < 1:
        raise PlanError("a team member's operation names its account by account_id, a number")
    return team, account


def _role(described: Described) -> Role:
    _keys("a change to a team member expects", described.preconditions, {"role"})
    role = described.preconditions["role"]
    for each in ROLES:
        if role == each:
            return each
    raise PlanError(f"a team member's role is one of {', '.join(ROLES)}, not {role!r}")


def _keys(what: str, values: Mapping[str, JSON], expected: set[str]) -> None:
    if set(values) != expected:
        raise PlanError(f"{what} {', '.join(sorted(expected))}, not {', '.join(sorted(values))}")
