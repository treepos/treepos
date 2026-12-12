"""A set in config: a list of plain values, each held once, as a tuple.

A value written again is the same value, so where config is read (`READ_ONCE`) it's read once, and
the reader warns of it. Anywhere else, such as a test double's state, it's a `WRITTEN_AGAIN`
problem, which the reader of config tells apart from every other. Values are compared by type as
well as value, as a policy's checks compare them, so `1` and `true` are two.
"""

from collections.abc import Mapping
from typing import Annotated, Any, cast

from pydantic import AfterValidator, BeforeValidator, Field, ValidationInfo
from pydantic_core import PydanticCustomError

from treepos.framework.many import as_tuple, one_or_many, one_or_many_schema

WRITTEN_TWICE = "duplicate_entry"  # the type of the error for a value that must be unique
WRITTEN_AGAIN = "written_again"  # the type of the problem for a value a set holds already
READ_ONCE: Mapping[str, bool] = {"read_once": True}  # the context reading config: repeats once


def written_twice(value: object, why: str) -> PydanticCustomError:
    """The error for a value written twice where it names one thing, such as a rule's handle, of the
    type `WRITTEN_TWICE`."""
    return PydanticCustomError(
        WRITTEN_TWICE, "{value} is written twice: {why}", {"value": repr(value), "why": why}
    )


def _once(values: tuple[Any, ...], info: ValidationInfo) -> tuple[Any, ...]:
    first: dict[tuple[object, object], object] = {}
    repeats: dict[tuple[object, object], object] = {}
    for value in cast(tuple[object, ...], values):
        key = (cast(object, type(value)), value)
        (repeats if key in first else first).setdefault(key, value)
    if not repeats:
        return values
    if info.context is not None and info.context.get("read_once"):
        return tuple(first.values())
    written = ", ".join(map(repr, repeats.values()))
    raise PydanticCustomError(WRITTEN_AGAIN, "{values} written again", {"values": written})


type Set[T] = Annotated[tuple[T, ...], BeforeValidator(as_tuple), AfterValidator(_once)]
"""A list in config of plain values, each held once, in the order first written. Its values are
compared exactly, so they're hashable plain values such as handles; names GitHub compares another
way, such as former names, are made unique where they're read."""

type OneOrSet[T] = Annotated[
    tuple[T, ...],
    BeforeValidator(one_or_many),
    AfterValidator(_once),
    Field(json_schema_extra=one_or_many_schema),
]
"""A field taking one plain value or a list of them, each held once, as `Set` holds them."""
