"""Objects written inside other objects: how a model marks them, and where they're found.

A model holds objects in its fields: directly, in a tuple or an optional value, and in the models
those fields hold. Never in a mapping, since no key in config is a name, nor in a set, which has
no order. A field is named by its path through the models, `github.members`, each part as config
writes it: its alias, where a Python keyword such as `from` can't be its name. `holding_fields`
reads a model's type, for `compile_kind` to check what a line accepts in each field; `held_in`
reads a model's values, for the walk. A type `holding_fields` accepts holds nothing `held_in`
can't reach.
"""

from collections.abc import Iterator
from dataclasses import dataclass
from typing import Any, cast, get_args, get_origin

from pydantic import BaseModel

from treepos.core.paths import FieldPath
from treepos.framework.errors import DefinitionError

type Held = dict[str, object]
"""An object written inside another. Its holder checks only that it's a mapping; the walk then
checks it against its own kind and version."""


@dataclass(frozen=True)
class Holds:
    """Marks a model's field as holding objects of these kinds.

    Written as `Annotated[Many[Held], Holds("repository")]`. Holding a contract, such as
    `Holds("member_source")`, takes every implementation of it.
    """

    kinds: tuple[str, ...]

    def __init__(self, *kinds: str) -> None:
        object.__setattr__(self, "kinds", kinds)


def holding_fields(model: type[BaseModel]) -> dict[str, Holds]:
    """Each field of a model's type that holds objects, by its path, and what it holds. A model
    that holds objects in a mapping is refused, and so is one where a path, through models a
    field may hold any of, holds different kinds in each: a value can't say which it meant."""
    fields: dict[str, Holds] = {}
    for path, holds in _holds(model, ""):
        if fields.get(path, holds) != holds:
            raise DefinitionError(f"{model.__name__}: {path} holds different kinds by its type")
        fields[path] = holds
    return fields


def held_in(model: BaseModel) -> Iterator[tuple[FieldPath, str, Holds, Held]]:
    """Each object a model's values hold, where it is, its field's path, and what that holds."""
    for at, holds, held in _held_in(model, FieldPath()):
        yield at, field_of(at), holds, held


def field_of(at: FieldPath) -> str:
    """The path of the field `at` is in: its names, without the indexes of list items."""
    return ".".join(part for part in at.parts if isinstance(part, str))


def _holds(model: type[BaseModel], prefix: str) -> Iterator[tuple[str, Holds]]:
    for name, info in model.model_fields.items():
        where = f"{model.__name__}.{name}"
        path = f"{prefix}{info.alias or name}"
        markers = [m for m in info.metadata if isinstance(m, Holds)]
        if len(markers) > 1:
            raise DefinitionError(f"{where} says what it holds twice")
        for holds in markers:
            if not holds.kinds:
                raise DefinitionError(f"{where} holds no kinds")
            yield path, holds
        for inner in _models_in(info.annotation, where):
            yield from _holds(inner, f"{path}.")


def _models_in(annotation: object, where: str) -> Iterator[type[BaseModel]]:
    if isinstance(annotation, type) and issubclass(annotation, BaseModel):
        yield annotation
        return
    args = get_args(annotation)
    origin = get_origin(annotation)
    if origin in _UNREAD and any(_models_in(arg, where) for arg in args):
        raise DefinitionError(f"{where} keeps objects in a {_UNREAD[origin]}, which nothing reads")
    for arg in args:
        yield from _models_in(arg, where)


_UNREAD: dict[object, str] = {dict: "mapping", set: "set", frozenset: "set"}


def _held_in(model: BaseModel, at: FieldPath) -> Iterator[tuple[FieldPath, Holds, Held]]:
    for name, info in type(model).model_fields.items():
        here = at / FieldPath((info.alias or name,))
        holds = _marker(info.metadata)
        for index, value in _items(getattr(model, name)):
            where = here if index is None else here / FieldPath((index,))
            if holds is not None:
                yield where, holds, value
            elif isinstance(value, BaseModel):
                yield from _held_in(value, where)


def _marker(metadata: list[Any]) -> Holds | None:
    return next((m for m in metadata if isinstance(m, Holds)), None)


def _items(value: object) -> Iterator[tuple[int | None, Any]]:
    if isinstance(value, list | tuple):
        yield from enumerate(cast(list[Any], value))
    elif value is not None:
        yield None, value
