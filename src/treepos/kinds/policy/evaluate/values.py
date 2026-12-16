"""An object's values: the fields its own content writes, its kind's defaults, and the
values as it ends up, a write that isn't writable left as the default.

A field is written when the object's content sets it; a nested model's own fields are written as
its content sets them; anything else, a list or a held object among them, is written whole. A
path its kind doesn't have holds no value, and a field with no default holds none unwritten.

A check reads an object held in a field only by its `kind`, and never steps into a list of them:
each object's own fields are checked by the rules on its kind.
"""

from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from functools import cache
from typing import Any, cast

from pydantic import BaseModel
from pydantic_core import PydanticUndefined

from treepos.framework.holds import holding_fields
from treepos.kinds.policy.patterns.field_path import EACH, Concrete, FieldPathPattern

MISSING = object()  # no value at a path


@dataclass(frozen=True)
class HeldObject:
    """An object held in a field, as a check reads it: its kind, and nothing else."""

    kind: object


@dataclass(frozen=True)
class HeldList:
    """A list of objects held in a field, which a check never steps into."""


def written(spec: BaseModel) -> tuple[Concrete, ...]:
    """Each path, as config writes it, that `spec`'s content sets, nested models by field."""
    return tuple(_written(spec, ()))


def _written(model: BaseModel, prefix: Concrete) -> Iterator[Concrete]:
    for name, info in type(model).model_fields.items():
        if name not in model.model_fields_set:
            continue
        path = (*prefix, info.alias or name)
        value = getattr(model, name)
        if isinstance(value, BaseModel):
            yield from _written(value, path)
        else:
            yield path


def dumped(spec: BaseModel) -> dict[str, Any]:
    """`spec`'s values, as config writes them, every field's whether written or not, and an object
    held in a field as a check reads it."""
    return _opaque(spec.model_dump(by_alias=True, mode="json"), type(spec))


def _opaque(values: dict[str, Any], spec_type: type[BaseModel]) -> dict[str, Any]:
    for path in _held_paths(spec_type):
        holder: object = values
        *steps, last = path
        for step in steps:
            holder = inner(holder, step)
        if isinstance(holder, dict):
            fields = cast(dict[str, object], holder)
            value = fields.get(last)
            if isinstance(value, list):
                fields[last] = HeldList()
            elif isinstance(value, dict):
                fields[last] = HeldObject(cast(dict[str, object], value).get("kind"))
    return values


def held_paths(spec: BaseModel) -> tuple[tuple[str, ...], ...]:
    """Each path of `spec`'s kind that holds objects, as its field names."""
    return _held_paths(type(spec))


@cache
def _held_paths(spec_type: type[BaseModel]) -> tuple[tuple[str, ...], ...]:
    return tuple(tuple(path.split(".")) for path in holding_fields(spec_type))


def default_at(spec_type: type[BaseModel], path: Concrete) -> object:
    """The default of the field at `path` in `spec_type`, as config writes it, or `MISSING`."""
    model: type[BaseModel] | None = spec_type
    value: object = MISSING
    for step in path:
        if model is not None:
            info = next((i for n, i in model.model_fields.items() if (i.alias or n) == step), None)
            if info is None:
                return MISSING
            default = info.get_default(call_default_factory=True)
            nested = info.annotation if isinstance(info.annotation, type) else None
            if default is PydanticUndefined:
                if nested is not None and issubclass(nested, BaseModel):
                    model, value = nested, MISSING
                    continue
                return MISSING
            value = (  # as JSON, so a step into a list default finds its item
                default.model_dump(by_alias=True, mode="json")
                if isinstance(default, BaseModel)
                else _json(default)
            )
            model = None
        else:
            value = inner(value, step)
            if value is MISSING:
                return MISSING
    return MISSING if model is not None else _json(value)


def effective(spec: BaseModel, refused: Iterable[Concrete]) -> dict[str, Any]:
    """`spec`'s values as it ends up: each refused path back to its field's default."""
    values = spec.model_dump(by_alias=True, mode="json")
    for path in refused:
        _reset(values, path, default_at(type(spec), path))
    return _opaque(values, type(spec))


def at(values: object, pattern: FieldPathPattern) -> list[object] | None:
    """The values at `pattern`, each element's where it has `[]`; none if a step isn't there."""
    found: list[object] = [values]
    for segment in pattern.segments:
        stepped: list[object] = []
        for value in found:
            if segment == EACH:
                if not isinstance(value, list):
                    return None
                stepped.extend(cast(list[object], value))
            else:
                found_in = inner(value, segment)
                if found_in is MISSING:
                    return None
                stepped.append(found_in)
        found = stepped
    return found


def inner(value: object, step: str | int) -> object:
    """What `value` holds at `step`, or `MISSING`."""
    if isinstance(value, HeldObject):
        return value.kind if step == "kind" else MISSING
    if isinstance(value, dict) and isinstance(step, str):
        return cast(dict[str, object], value).get(step, MISSING)
    if isinstance(value, list) and isinstance(step, int):
        items = cast(list[object], value)
        return items[step] if 0 <= step < len(items) else MISSING
    return MISSING


def _reset(values: dict[str, Any], path: Concrete, default: object) -> None:
    holder: object = values
    for step in path[:-1]:
        holder = inner(holder, step)
        if holder is MISSING:
            return
    last = path[-1]
    if isinstance(holder, dict) and isinstance(last, str):
        target = cast(dict[str, object], holder)
        if default is MISSING:
            target.pop(last, None)
        else:
            target[last] = default


def _json(value: object) -> object:
    """A default as JSON holds it: a tuple a list."""
    if isinstance(value, tuple):
        return [_json(each) for each in cast(tuple[object, ...], value)]
    return value
