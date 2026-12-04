"""A tree's ID: its identity, which its runner object declares and its marks name it by, written
once. Lowercase letters, digits and single hyphens, at most 58, such as a UUID, so a node's ID
under it fits in a mark."""

import re
from typing import Annotated

from pydantic import AfterValidator, WithJsonSchema

_TREE_ID = re.compile(r"[a-z0-9]+(-[a-z0-9]+)*")
MAX = 58  # characters: with `/` and a node's 16-character hash, a mark's 75


def _tree_id(text: str) -> str:
    if len(text) > MAX or not _TREE_ID.fullmatch(text):
        raise ValueError(
            f"{text!r} isn't a tree ID: lowercase letters, digits and single hyphens, at most {MAX}"
        )
    return text


type TreeId = Annotated[
    str,
    AfterValidator(_tree_id),
    WithJsonSchema({"type": "string", "pattern": f"^{_TREE_ID.pattern}$", "maxLength": MAX}),
]
