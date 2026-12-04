"""A variable's or a secret's name, as GitHub takes one: letters, digits and underscores, not
starting with a digit or `GITHUB_`, compared ignoring case."""

import re
from typing import Annotated

from pydantic import AfterValidator, WithJsonSchema

_NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")


def _secret_name(name: str) -> str:
    if not _NAME.fullmatch(name) or name.upper().startswith("GITHUB_"):
        raise ValueError(
            f"{name!r} isn't a secret's name: letters, digits and underscores, not starting with"
            " a digit or GITHUB_"
        )
    return name


type SecretName = Annotated[
    str,
    AfterValidator(_secret_name),
    WithJsonSchema({"type": "string", "pattern": f"^{_NAME.pattern}$"}),
]
