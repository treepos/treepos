"""An object's values: the fields its own content writes, and every field's value, written or its
kind's default.

A field is written when the object's content sets it; a nested model's own fields are written as
its content sets them; a list of plain values element by element, each element's own fields as it
sets them, and a list written empty as the list; anything else, a held object or a list of them
among them, is written whole. A path its kind doesn't have holds no value, and a field with no
default holds none unwritten.

A check reads an object held in a field only by its `kind`, and never steps into a list of them:
each object's own fields are checked by the rules on its kind.
"""

from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from functools import cache
from typing import Any, cast

from pydantic import BaseModel

from treepos.framework.holds import holding_fields
from treepos.kinds.policy.patterns.field_path import EACH, Concrete, FieldPathPattern

MISSING = object()  # no value at a path

type HeldPaths = tuple[tuple[str, ...], ...]  # the paths of a kind that hold objects, by name


@dataclass(frozen=True)
class HeldObject:
    """An object held in a field, as a check reads it: its kind, and nothing else."""

    kind: object


@dataclass(frozen=True)
class HeldList:
    """A list of objects held in a field, which a check never steps into."""


def written(spec: BaseModel) -> tuple[Concrete, ...]:
    """Each path, as config writes it, that `spec`'s content sets: nested models by field, and a
    list of plain values by element."""
    return tuple(_written(spec, (), _held_paths(type(spec))))


def _written(model: BaseModel, prefix: Concrete, held: HeldPaths) -> Iterator[Concrete]:
    for name, info in type(model).model_fields.items():
        if name not in model.model_fields_set:
            continue
        path = (*prefix, info.alias or name)
        yield from _value(getattr(model, name), path, held)


def _value(value: object, path: Concrete, held: HeldPaths) -> Iterator[Concrete]:
    if tuple(s for s in path if isinstance(s, str)) in held:
        yield path  # objects held in a field are written whole
    elif isinstance(value, BaseModel):
        fields = tuple(_written(value, path, held))
        yield from fields or (path,)  # a model written empty is a write of its own place
    elif isinstance(value, list | tuple) and value:
        for index, item in enumerate(cast(Sequence[object], value)):
            yield from _value(item, (*path, index), held)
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
    if pattern.open:  # each field present under it
        fields: list[object] = []
        for value in found:
            if not isinstance(value, dict):
                return None
            fields.extend(cast(dict[str, object], value).values())
        found = fields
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
