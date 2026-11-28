"""A tree's ID: its identity, which its runner object declares and its marks name it by, written
once. Lowercase letters, digits and single hyphens, at most 64, such as a UUID."""

import re
from typing import Annotated

from pydantic import AfterValidator

_TREE_ID = re.compile(r"[a-z0-9]+(-[a-z0-9]+)*")


def _tree_id(text: str) -> str:
    if len(text) > 64 or not _TREE_ID.fullmatch(text):
        raise ValueError(
            f"{text!r} isn't a tree ID: lowercase letters, digits and single hyphens, at most 64"
        )
    return text


type TreeId = Annotated[str, AfterValidator(_tree_id)]
