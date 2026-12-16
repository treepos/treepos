"""An object's values: the fields its own content writes, its kind's defaults, and the
values as it ends up, a write that isn't writable left as the default.

A field is written when the object's content sets it; a nested model's own fields are written as
its content sets them; a list of plain values element by element, each element's own fields as it
sets them, and a list written empty as the list; anything else, a held object or a list of them
among them, is written whole. A path its kind doesn't have holds no value, and a field with no
default holds none unwritten.

A check reads an object held in a field only by its `kind`, and never steps into a list of them:
each object's own fields are checked by the rules on its kind.
"""

from collections.abc import Iterable, Iterator, Sequence
from dataclasses import dataclass
from functools import cache
from typing import Any, cast, get_args

from pydantic import BaseModel
from pydantic_core import PydanticUndefined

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


def default_at(spec_type: type[BaseModel], path: Concrete) -> object:
    """The default of the field at `path` in `spec_type`, as config writes it, or `MISSING`."""
    model: type[BaseModel] | None = spec_type
    value: object = MISSING
    for index, step in enumerate(path):
        if model is not None:
            if type(step) is int:
                continue  # an element of a list of models: its own fields' defaults follow
            info = next((i for n, i in model.model_fields.items() if (i.alias or n) == step), None)
            if info is None:
                return MISSING
            element = _element_model(info.annotation)
            if element is not None and index + 1 < len(path) and type(path[index + 1]) is int:
                model = element
                continue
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


def _element_model(annotation: object) -> type[BaseModel] | None:
    """The model a list field's elements are, if they're models: an argument of a list's, an
    alias's such as `Many[...]`, or a union's."""
    for arg in cast(tuple[object, ...], get_args(annotation)):
        if (inside := _element_model(arg)) is not None:
            return inside
        if isinstance(arg, type) and issubclass(arg, BaseModel):
            return arg
    return None


def effective(spec: BaseModel, refused: Iterable[Concrete]) -> dict[str, Any]:
    """`spec`'s values as it ends up: each refused path back to its field's default, and a refused
    element of a list of plain values left out of it."""
    values = spec.model_dump(by_alias=True, mode="json")
    for path in sorted(refused, key=_last_index_first, reverse=True):
        _reset(values, path, default_at(type(spec), path))
    return _opaque(values, type(spec))


def _last_index_first(path: Concrete) -> tuple[int, ...]:
    """A key putting a list's later elements first, so leaving one out moves none still to come."""
    return tuple(step if type(step) is int else -1 for step in path)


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
    elif isinstance(holder, list) and type(last) is int:
        items = cast(list[object], holder)
        if 0 <= last < len(items):
            del items[last]


def _json(value: object) -> object:
    """A default as JSON holds it: a tuple a list."""
    if isinstance(value, tuple):
        return [_json(each) for each in cast(tuple[object, ...], value)]
    return value
