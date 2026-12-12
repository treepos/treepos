"""A set in config: a list whose values are each held once, as a tuple.

A value written again is the same value, so where config is read (`READ_ONCE`) it's read once, and
the reader warns of it. Anywhere else, such as a test double's state, it's a `WRITTEN_AGAIN`
problem, which the reader of config tells apart from every other.
"""

from collections.abc import Mapping
from typing import Annotated, Any

from pydantic import AfterValidator, BeforeValidator, ValidationInfo
from pydantic_core import PydanticCustomError

from treepos.framework.many import as_tuple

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
    repeats = tuple(dict.fromkeys(v for i, v in enumerate(values) if v in values[:i]))
    if not repeats:
        return values
    if info.context is not None and info.context.get("read_once"):
        return tuple(dict.fromkeys(values))
    written = ", ".join(map(repr, repeats))
    raise PydanticCustomError(WRITTEN_AGAIN, "{values} written again", {"values": written})


type Set[T] = Annotated[tuple[T, ...], BeforeValidator(as_tuple), AfterValidator(_once)]
"""A list in config whose values are each held once, in the order first written. Its values are
compared exactly, so they're hashable plain values such as handles; names GitHub compares another
way, such as former names, are made unique where they're read."""
