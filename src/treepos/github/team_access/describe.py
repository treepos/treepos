"""A team's access's operations as the plan format writes them.

Each targets a `team_access`, naming the org, the repo by name and the team by slug: a grant is
`add`, expecting no access, a change of role is `update`, and a revoke is `remove`; a change or a
revoke expects the role its plan saw.
"""

from collections.abc import Mapping

from treepos.core.json import JSON
from treepos.framework.described import Described
from treepos.github.team_access.operations import Change, Grant, Revoke, TeamAccessOperation
from treepos.github.type_names import TEAM_ACCESS as TYPE_NAME


def describe(operation: TeamAccessOperation, org: str) -> Described:
    target: dict[str, JSON] = {
        "kind": TYPE_NAME,
        "org": org,
        "repo": operation.repo,
        "team": operation.team,
    }
    match operation:
        case Grant(role=role):
            return Described("add", target, {"absent": True}, {"role": role})
        case Change(role=role, expect=expect):
            return Described("update", target, _seen(expect), {"role": role})
        case Revoke(expect=expect):
            return Described("remove", target, _seen(expect), {})


def _seen(expect: Mapping[str, object]) -> dict[str, JSON]:
    role = expect.get("role")
    if set(expect) != {"role"} or not isinstance(role, str):
        raise TypeError(f"a change to a team's access expects its role, and only that: {expect}")
    return {"role": role}
