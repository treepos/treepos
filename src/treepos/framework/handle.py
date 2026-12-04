"""A handle: the tree's own name for an object, never anything on GitHub."""

import re
from typing import Annotated

from pydantic import AfterValidator, WithJsonSchema

_HANDLE = re.compile(r"[a-z0-9]+(-[a-z0-9]+)*")
_MAX = 64


def _handle(text: str) -> str:
    if len(text) > _MAX or not _HANDLE.fullmatch(text):
        raise ValueError(
            f"{text!r} isn't a handle: lowercase letters, digits and single hyphens, at most {_MAX}"
        )
    return text


type Handle = Annotated[
    str,
    AfterValidator(_handle),
    WithJsonSchema({"type": "string", "pattern": f"^{_HANDLE.pattern}$", "maxLength": _MAX}),
]
