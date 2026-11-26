"""A list in config, held as a tuple so a model stays immutable."""

from typing import Annotated, cast

from pydantic import BeforeValidator


def _as_tuple(value: object) -> object:
    return tuple(cast(list[object], value)) if isinstance(value, list) else value


type Many[T] = Annotated[tuple[T, ...], BeforeValidator(_as_tuple)]
"""A list in config, held as a tuple. Its items stay strict."""
