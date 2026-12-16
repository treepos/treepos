"""The mark properties' definition read back from the plan format, exactly as `describe` writes
it, each definition checked against the model; anything else, or another org named, is a
`PlanError`."""

import json
from dataclasses import fields

from pydantic import TypeAdapter, ValidationError

from treepos.core.json import JSON
from treepos.framework.described import Described
from treepos.framework.plan_error import PlanError
from treepos.github.mark_properties.model import Definition
from treepos.github.mark_properties.operations import DefineMarkProperties
from treepos.github.type_names import MARK_PROPERTIES as TYPE_NAME

_DEFINITION = TypeAdapter(Definition)
_FIELDS = {each.name for each in fields(Definition)}


def read_back(described: Described, org: str) -> DefineMarkProperties:
    if dict(described.target) != {"kind": TYPE_NAME, "org": org}:
        raise PlanError(f"defining the mark properties targets the org {org}, and only that")
    if described.op != "define":
        raise PlanError(f"{described.op} isn't an operation on the mark properties: define")
    if dict(described.preconditions) != {"absent": True}:
        raise PlanError("defining the mark properties expects none defined, and only that")
    listed = described.changes.get("definitions")
    if set(described.changes) != {"definitions"} or not isinstance(listed, list):
        raise PlanError("defining the mark properties lists its definitions, and only them")
    return DefineMarkProperties(tuple(_definition(each) for each in listed))


def _definition(each: JSON) -> Definition:
    if not isinstance(each, dict) or set(each) != _FIELDS:
        raise PlanError(f"a mark property is defined by {', '.join(sorted(_FIELDS))}, not {each!r}")
    try:
        return _DEFINITION.validate_json(json.dumps(each), strict=True)
    except ValidationError as error:
        raise PlanError(f"a mark property can't be defined as {each!r}: {error}") from error
