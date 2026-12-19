"""A team's access's operation read back from the plan format, exactly as `describe` writes it.

Whatever else is written, or another org named, is a `PlanError`, so no operation it can't
account for is run.
"""

from collections.abc import Mapping

from treepos.core.json import JSON
from treepos.framework.described import Described
from treepos.framework.plan_error import PlanError
from treepos.github.team_access.model import ROLES, Role
from treepos.github.team_access.operations import Change, Grant, Revoke, TeamAccessOperation
from treepos.github.type_names import TEAM_ACCESS as TYPE_NAME


def read_back(described: Described, org: str) -> TeamAccessOperation:
    repo, team = _target(described.target, org)
    match described.op:
        case "add":
            absent = described.preconditions
            if set(absent) != {"absent"} or absent["absent"] is not True:
                raise PlanError("granting a team access expects it to have none")
            return Grant(repo, team, _changed(described))
        case "update":
            return Change(repo, team, _changed(described), expect={"role": _seen(described)})
        case "remove":
            if described.changes:
                raise PlanError("a removal changes nothing")
            return Revoke(repo, team, expect={"role": _seen(described)})
        case op:
            raise PlanError(f"{op} isn't an operation on a team's access")


def _target(target: Mapping[str, JSON], org: str) -> tuple[str, str]:
    kind = target.get("kind")
    if kind != TYPE_NAME:
        raise PlanError(f"a team's access's operation targets a {kind}, not a team's access")
    _keys("a team's access's operation targets", target, {"kind", "org", "repo", "team"})
    if target["org"] != org:
        raise PlanError(f"a team's access's operation names the org {target['org']}, not {org}")
    repo, team = target["repo"], target["team"]
    if not isinstance(repo, str) or not repo:
        raise PlanError("a team's access's operation names its repo by name")
    if not isinstance(team, str) or not team:
        raise PlanError("a team's access's operation names its team by slug")
    return repo, team


def _changed(described: Described) -> Role:
    _keys("a team's access's change sets", described.changes, {"role"})
    return _role(described.changes["role"])


def _seen(described: Described) -> Role:
    _keys("a change to a team's access expects", described.preconditions, {"role"})
    return _role(described.preconditions["role"])


def _role(role: JSON) -> Role:
    for each in ROLES:
        if role == each:
            return each
    raise PlanError(f"a team's role on a repo is one of {', '.join(ROLES)}, not {role!r}")


def _keys(what: str, values: Mapping[str, JSON], expected: set[str]) -> None:
    if set(values) != expected:
        raise PlanError(f"{what} {', '.join(sorted(expected))}, not {', '.join(sorted(values))}")
