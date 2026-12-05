"""A field that holds one of several plain things, a union, refusing what's none of them as one
problem saying what it holds, where pydantic would give one for each thing, named as a Python type.

Only for a union of plain types (text, numbers, true or false): a branch with a rule of its own,
such as a length, would have its own message replaced by this one."""

from collections.abc import Callable
from typing import Any

from pydantic import ValidationError, WrapValidator

from treepos.framework.written import any_of, written_as


def one_of(*holds: str) -> WrapValidator:
    """For `Annotated[A | B, one_of(A_WORDS, B_WORDS)]`: a value that's none of them is refused
    saying the field holds any of `holds`, and what the value was written as."""
    said = any_of(*holds)

    def check(value: Any, handler: Callable[[Any], Any]) -> Any:
        try:
            return handler(value)
        except ValidationError:
            raise ValueError(f"is {said}, not {written_as(value)}") from None

    return WrapValidator(check)
