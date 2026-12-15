"""A team member's operations as the plan format writes them.

Each targets a `team_member`, naming the org, the team by slug and the account by ID: adding
someone is `add`, expecting them absent; making a maintainer a plain member is `update`, setting
the role; a removal is `remove`. A change expects them as its plan saw them.
"""

from collections.abc import Mapping

from treepos.core.json import JSON
from treepos.framework.described import Described
from treepos.github.team_member.model import MEMBER
from treepos.github.team_member.operations import Add, Demote, Remove, TeamMemberOperation
from treepos.github.type_names import TEAM_MEMBER as TYPE_NAME


def describe(operation: TeamMemberOperation, org: str) -> Described:
    match operation:
        case Add(team=team, account=account):
            return Described("add", _target(org, team, account), {"absent": True}, {})
        case Demote(team=team, account=account, expect=expect):
            target = _target(org, team, account)
            return Described("update", target, _seen(expect), {"role": MEMBER})
        case Remove(team=team, account=account, expect=expect):
            return Described("remove", _target(org, team, account), _seen(expect), {})


def _target(org: str, team: str, account: int) -> dict[str, JSON]:
    return {"kind": TYPE_NAME, "org": org, "team": team, "account_id": account}


def _seen(expect: Mapping[str, object]) -> dict[str, JSON]:
    role = expect.get("role")
    if set(expect) != {"role"} or not isinstance(role, str):
        raise TypeError(f"a change to a team member expects their role, and only that: {expect}")
    return {"role": role}
