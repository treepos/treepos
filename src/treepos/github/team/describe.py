"""A team's operations as the plan format writes them.

A create names its org and the team, and expects no team by that name; an update or a delete
names the team by GitHub's ID, with its slug for whoever reads the plan, and expects the live
values its plan read.
"""

from collections.abc import Mapping

from treepos.core.json import JSON
from treepos.framework.described import Described
from treepos.github.team.operations import CreateTeam, DeleteTeam, TeamOperation, UpdateTeam
from treepos.github.team.provider import PROVIDER
from treepos.github.team.settings import OWN
from treepos.github.type_names import TEAM as TYPE_NAME


def describe(operation: TeamOperation, org: str) -> Described:
    match operation:
        case CreateTeam(team=team):
            target: dict[str, JSON] = {"kind": TYPE_NAME, "org": org, "name": team.name}
            settings = {f: getattr(team, f) for f in OWN if f != "name"}  # named in target
            settings |= {f: v for f in PROVIDER if (v := getattr(team, f)) is not None}
            return Described("create", target, {"absent": True}, _json(settings))
        case UpdateTeam(slug=slug, changes=changes, expect=expect):
            return Described("update", _by_id(slug, expect), _preconditions(expect), _json(changes))
        case DeleteTeam(slug=slug, expect=expect):
            return Described("delete", _by_id(slug, expect), _preconditions(expect), {})


def _by_id(slug: str, expect: Mapping[str, object]) -> dict[str, JSON]:
    team_id = expect.get("id")
    if not isinstance(team_id, int):
        raise TypeError(
            f"team {slug}'s operation expects no ID, which every change to a live team does"
        )
    return {"kind": TYPE_NAME, "team_id": team_id, "slug": slug}


def _preconditions(expect: Mapping[str, object]) -> dict[str, JSON]:
    return _json({name: value for name, value in expect.items() if name != "id"})  # in target


def _json(values: Mapping[str, object]) -> dict[str, JSON]:
    """A team's values, each a string, a number or none, as JSON."""
    json: dict[str, JSON] = {}
    for name, value in values.items():
        if not (value is None or isinstance(value, str | int)):
            raise TypeError(f"a team's {name} is {value!r}, which a plan can't write")
        json[name] = value
    return json
