"""Resolving a plain scalar by YAML 1.2's core schema.

So `no`, `yes` and `on` stay strings, `22` and `1.10` are numbers, and `2027-11-10` is a string,
since the core schema has no date type. A quoted or block scalar is always a string.
"""

import math
import re

from treepos.core.json import JSON

_NULL = re.compile(r"~|null|Null|NULL|")
_TRUE = re.compile(r"true|True|TRUE")
_FALSE = re.compile(r"false|False|FALSE")
_DECIMAL = re.compile(r"[-+]?[0-9]+")
_OCTAL = re.compile(r"0o[0-7]+")
_HEX = re.compile(r"0x[0-9a-fA-F]+")
_FLOAT = re.compile(r"[-+]?(\.[0-9]+|[0-9]+(\.[0-9]*)?)([eE][-+]?[0-9]+)?")
_NOT_A_JSON_NUMBER = re.compile(r"[-+]?\.(inf|Inf|INF)|\.(nan|NaN|NAN)")


class NotJSON(ValueError):
    """A scalar YAML allows but the engine can't hold, such as `.inf`."""


def resolve_plain(text: str) -> JSON:
    """The value of an unquoted scalar."""
    if _NULL.fullmatch(text):
        return None
    if _TRUE.fullmatch(text):
        return True
    if _FALSE.fullmatch(text):
        return False
    if _DECIMAL.fullmatch(text):
        return _integer(text, 10)
    if _OCTAL.fullmatch(text):
        return _integer(text[2:], 8)
    if _HEX.fullmatch(text):
        return _integer(text[2:], 16)
    if _FLOAT.fullmatch(text):
        number = float(text)
        if not math.isfinite(number):
            raise NotJSON(f"{text} is too large a number to hold")
        return number
    if _NOT_A_JSON_NUMBER.fullmatch(text):
        raise NotJSON(f"{text} is a number JSON can't hold")
    return text


def _integer(digits: str, base: int) -> int:
    try:
        return int(digits, base)
    except ValueError as error:  # Python refuses to read more than 4300 digits
        raise NotJSON(f"a number of {len(digits)} digits is too long to hold") from error
