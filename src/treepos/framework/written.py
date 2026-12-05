"""What a value written in config is, and what a field holds, in a config's words rather than
Python's: for a problem that says what a field holds and what was written instead."""

import datetime
from collections.abc import Mapping
from typing import Any

TEXT = "text"
WHOLE_NUMBER = "a whole number"
DECIMAL_NUMBER = "a decimal number"
NUMBER = "a number"  # whole or decimal
TRUE_OR_FALSE = "true or false"
MAPPING = "a mapping"
LIST = "a list"
DATE = "a date"


def written_as(value: Any) -> str:
    """What `value` is, as config writes it."""
    if isinstance(value, bool):
        return TRUE_OR_FALSE
    if isinstance(value, int):
        return WHOLE_NUMBER
    if isinstance(value, float):
        return DECIMAL_NUMBER
    if isinstance(value, str):
        return TEXT
    if isinstance(value, Mapping):
        return MAPPING
    if isinstance(value, list | tuple):
        return LIST
    if isinstance(value, datetime.date):
        return DATE
    return "something else"


def any_of(*holds: str) -> str:
    """`holds` as one thing a field holds: "text, a number or true or false"."""
    return holds[0] if len(holds) == 1 else f"{', '.join(holds[:-1])} or {holds[-1]}"
