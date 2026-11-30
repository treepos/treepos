"""An object's values: the fields its own content writes, the defaults of its version, and the
values as it ends up, a write that isn't writable left as the default.

A field is written when the object's content sets it; a nested model's own fields are written as
its content sets them; anything else, a list or a held object among them, is written whole. A
path its version doesn't have holds no value, and a field with no default holds none unwritten.
"""

from collections.abc import Iterable, Iterator
from typing import Any, cast

from pydantic import BaseModel
from pydantic_core import PydanticUndefined

from treepos.framework.patterns.field_path import EACH, Concrete, FieldPathPattern

MISSING = object()  # no value at a path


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
    """`spec`'s values, as config writes them, every field's whether written or not."""
    return spec.model_dump(by_alias=True, mode="json")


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
            value = _step(value, step)
            if value is MISSING:
                return MISSING
    return MISSING if model is not None else _json(value)


def effective(spec: BaseModel, refused: Iterable[Concrete]) -> dict[str, Any]:
    """`spec`'s values as it ends up: each refused path back to its version's default."""
    values = dumped(spec)
    for path in refused:
        _reset(values, path, default_at(type(spec), path))
    return values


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
                inner = _step(value, segment)
                if inner is MISSING:
                    return None
                stepped.append(inner)
        found = stepped
    return found


def _step(value: object, step: str | int) -> object:
    if isinstance(value, dict) and isinstance(step, str):
        return cast(dict[str, object], value).get(step, MISSING)
    if isinstance(value, list) and isinstance(step, int):
        items = cast(list[object], value)
        return items[step] if 0 <= step < len(items) else MISSING
    return MISSING


def _reset(values: dict[str, Any], path: Concrete, default: object) -> None:
    holder: object = values
    for step in path[:-1]:
        holder = _step(holder, step)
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
