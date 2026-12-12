"""A set in config: a list whose values are each held once, as a tuple."""

from typing import Annotated, Any

from pydantic import AfterValidator, BeforeValidator
from pydantic_core import PydanticCustomError

from treepos.framework.many import as_tuple

WRITTEN_TWICE = "duplicate_entry"  # the type of the error for a value that must be unique


def written_twice(value: object, why: str) -> PydanticCustomError:
    """The error for a value written twice where it names one thing, such as a rule's handle, of the
    type `WRITTEN_TWICE`."""
    return PydanticCustomError(
        WRITTEN_TWICE, "{value} is written twice: {why}", {"value": repr(value), "why": why}
    )


def _once(values: tuple[Any, ...]) -> tuple[Any, ...]:
    return tuple(dict.fromkeys(values))


type Set[T] = Annotated[tuple[T, ...], BeforeValidator(as_tuple), AfterValidator(_once)]
"""A list in config whose values are each held once, in the order first written: a value written
again is the same value, so it's dropped. Its values are compared exactly, so they're hashable
plain values such as handles; names GitHub compares another way, such as former names, are made
unique where they're read."""
