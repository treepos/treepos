"""A tree's ID: its identity, which its marks name it by, written once. Lowercase letters, digits
and single hyphens, such as a UUID, no longer than a custom property's value, so it fits in a
mark."""

import re
from typing import Annotated

from pydantic import AfterValidator, WithJsonSchema

from treepos.github.values.value_length import VALUE_MAX as MAX

_TREE_ID = re.compile(r"[a-z0-9]+(-[a-z0-9]+)*")


def tree_id(text: str) -> str:
    """`text`, if it's a tree ID; a `ValueError` if not."""
    if len(text) > MAX or not _TREE_ID.fullmatch(text):
        raise ValueError(
            f"{text!r} isn't a tree ID: lowercase letters, digits and single hyphens, at most {MAX}"
        )
    return text


type TreeId = Annotated[
    str,
    AfterValidator(tree_id),
    WithJsonSchema({"type": "string", "pattern": f"^{_TREE_ID.pattern}$", "maxLength": MAX}),
]
