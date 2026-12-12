"""Writing a JSON object as strict YAML 1.2 that `parse` reads back as it was.

Each mapping is in YAML's block style, and each sequence's items and each leaf are JSON, which YAML
reads as written once what YAML can't hold raw is escaped.
"""

import json
from collections.abc import Iterable, Iterator, Mapping
from typing import cast

from treepos.core.json import JSON


def emit(value: Mapping[str, JSON]) -> str:
    """`value` as strict YAML 1.2, ending with a line break."""
    return "\n".join(_block(value, "") if value else ["{}"]) + "\n"


def _block(mapping: Mapping[str, object], indent: str) -> Iterator[str]:
    """A mapping in YAML's block style, each key, each sequence's items and each leaf as JSON."""
    for key, value in mapping.items():
        nested: object = value
        if isinstance(nested, Mapping) and nested:
            yield f"{indent}{_flow(key)}:"
            yield from _block(cast(Mapping[str, object], nested), indent + "  ")
        elif isinstance(nested, tuple | list) and nested:
            yield f"{indent}{_flow(key)}:"
            items = cast(Iterable[object], nested)
            yield from (f"{indent}  - {_flow(item)}" for item in items)
        else:
            yield f"{indent}{_flow(key)}: {_flow(cast(object, nested))}"


def _flow(value: object) -> str:
    """`value` as JSON, with what YAML can't hold raw escaped."""
    text = json.dumps(value, ensure_ascii=False)
    return "".join(c if _printable(c) else f"\\u{ord(c):04x}" for c in text)


def _printable(c: str) -> bool:
    """Whether YAML reads `c` back as written: its printable set, less the characters a YAML 1.1
    reader takes as line breaks (NEL, LS and PS), which it would fold to a space."""
    code = ord(c)
    return (
        0x20 <= code <= 0x7E
        or 0xA0 <= code <= 0xD7FF
        or 0xE000 <= code <= 0xFFFD
        or code >= 0x10000
    ) and code not in (0x2028, 0x2029)
