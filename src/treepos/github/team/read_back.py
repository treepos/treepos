"""A team's operation read back from the plan format, exactly as `describe` writes it.

A create names its org and team, sets the team's other settings, and expects it absent. An update
or a delete names the team by ID and slug, and expects every setting as its plan saw it, as the
plan format's row for teams requires; an update changes at least one. Each value is checked
against the `Team` model. Whatever else is written, or another org named, is a `PlanError`, so
apply never runs an operation it can't account for.
"""

from collections.abc import Mapping, Set
from functools import cache
from typing import Any, get_type_hints

from pydantic import TypeAdapter, ValidationError

from treepos.core.json import JSON
from treepos.framework.described import Described
from treepos.framework.plan_error import PlanError
from treepos.github.team.model import Team
from treepos.github.team.operations import CreateTeam, DeleteTeam, TeamOperation, UpdateTeam
from treepos.github.team.own import OWN
from treepos.github.team.provider import PROVIDER
from treepos.github.team.settings import SETTINGS
from treepos.github.type_names import TEAM as TYPE_NAME

_BY_ID = {"kind", "team_id", "slug"}


def read_back(described: Described, org: str) -> TeamOperation:
    if described.target.get("kind") != TYPE_NAME:
        raise PlanError(f"a team's operation targets a {described.target.get('kind')}, not a team")
    match described.op:
        case "create":
            return _create(described, org)
        case "update":
            slug, team_id = _by_id(described)
            if not described.changes:
                raise PlanError(f"an update to team {slug} changes nothing")
            changes = _settings(described.changes, keys=set(described.changes))
            return UpdateTeam(slug, changes=changes, expect=_expect(described, team_id))
        case "delete":
            slug, team_id = _by_id(described)
            if described.changes:
                raise PlanError(f"deleting team {slug} changes nothing it lists")
            return DeleteTeam(slug, expect=_expect(described, team_id))
        case op:
            raise PlanError(f"{op} isn't an operation on a team: create, update or delete")


def _create(described: Described, org: str) -> CreateTeam:
    target = described.target
    _keys("a team's create targets", target, {"kind", "org", "name"})
    if target["org"] != org:
        raise PlanError(f"a team's create names the org {target['org']}, not {org}")
    if dict(described.preconditions) != {"absent": True}:
        raise PlanError("a team's create expects it absent, and only that")
    _keys("a team's create sets", described.changes, set(OWN) - {"name"}, set(PROVIDER))
    settings = _settings(
        {"name": target["name"], **described.changes}, keys=set(described.changes) | {"name"}
    )
    return CreateTeam(_adapter(Team).validate_python(settings))  # each value checked strictly


def _by_id(described: Described) -> tuple[str, int]:
    _keys(f"a team's {described.op} targets", described.target, _BY_ID)
    slug, team_id = described.target["slug"], described.target["team_id"]
    if not isinstance(slug, str) or isinstance(team_id, bool) or not isinstance(team_id, int):
        raise PlanError("a change to a live team targets it by team_id, a number, and slug")
    return slug, team_id


def _expect(described: Described, team_id: int) -> dict[str, object]:
    _keys(f"a team's {described.op} expects", described.preconditions, set(OWN), set(PROVIDER))
    return {"id": team_id} | _settings(described.preconditions, keys=set(described.preconditions))


def _settings(values: Mapping[str, JSON], *, keys: Set[str]) -> dict[str, object]:
    """`values`, which are `keys`, each a setting with a value a team can hold."""
    _keys("a team's settings are", values, keys)
    unknown = set(values) - set(SETTINGS)
    if unknown:
        raise PlanError(f"{', '.join(sorted(unknown))} isn't a setting of a team")
    hints = get_type_hints(Team)
    for name, value in values.items():
        if name in PROVIDER and value is None:
            raise PlanError(f"a team's {name} is written only with a value")
        try:
            _adapter(hints[name]).validate_python(value, strict=True)
        except ValidationError as error:
            raise PlanError(f"a team's {name} can't be {value!r}: {error}") from error
    return dict(values)


def _keys(
    what: str, values: Mapping[str, JSON], expected: Set[str], optional: Set[str] = frozenset()
) -> None:
    """`values` has every `expected` key and some `optional` ones, and nothing else."""
    if not expected <= set(values) <= expected | optional:
        raise PlanError(f"{what} {', '.join(sorted(expected))}, not {', '.join(sorted(values))}")


@cache
def _adapter(hint: Any) -> TypeAdapter[Any]:
    return TypeAdapter(hint)
