"""A list in config, held as a tuple so a model stays immutable."""

from typing import Annotated, cast

from pydantic import BeforeValidator


def as_tuple(value: object) -> object:
    """A list as a tuple; anything else as it is, for its type to refuse."""
    return tuple(cast(list[object], value)) if isinstance(value, list) else value


type Many[T] = Annotated[tuple[T, ...], BeforeValidator(as_tuple)]
"""A list in config, held as a tuple. Its items stay strict."""
