"""A set in config: a list whose values are each written once, held as a tuple."""

from typing import Annotated, Any

from pydantic import AfterValidator, BeforeValidator, Field
from pydantic_core import PydanticCustomError

from treepos.framework.many import as_tuple

WRITTEN_TWICE = "duplicate_entry"  # the type of the error for a value written twice


def written_twice(value: object, why: str) -> PydanticCustomError:
    """The error for a value written twice, of the type `WRITTEN_TWICE`."""
    return PydanticCustomError(
        WRITTEN_TWICE, "{value} is written twice: {why}", {"value": repr(value), "why": why}
    )


def _once(values: tuple[Any, ...]) -> tuple[Any, ...]:
    seen: set[object] = set()
    for value in values:
        if value in seen:
            raise written_twice(value, "a set holds each value once")
        seen.add(value)
    return values


type Set[T] = Annotated[
    tuple[T, ...],
    BeforeValidator(as_tuple),
    AfterValidator(_once),
    Field(json_schema_extra={"uniqueItems": True}),
]
"""A list in config whose values are each written once, in the order written. Its values are
compared exactly, so they're hashable plain values such as handles; a set whose values GitHub
compares another way, such as team names by slug, checks that itself."""
