"""A list in config, held as a tuple so a model stays immutable, and how a field taking one value
or a list of them reads and describes itself."""

from typing import Annotated, cast

from pydantic import BeforeValidator
from pydantic.config import JsonDict


def as_tuple(value: object) -> object:
    """A list as a tuple; anything else as it is, for its type to refuse."""
    return tuple(cast(list[object], value)) if isinstance(value, list) else value


type Many[T] = Annotated[tuple[T, ...], BeforeValidator(as_tuple)]
"""A list in config, held as a tuple. Its items stay strict."""


def one_or_many(value: object) -> object:
    """A list as a tuple, and one value as a tuple of it."""
    return as_tuple(cast(object, value)) if isinstance(value, list) else (value,)


def one_or_many_schema(schema: JsonDict) -> None:
    """A list's schema as one item or a list of them, as `one_or_many` reads it."""
    many = dict(schema)
    schema.clear()
    schema["anyOf"] = [many["items"], many]
