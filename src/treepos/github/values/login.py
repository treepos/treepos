"""A GitHub login: an account's or an org's name on GitHub, letters, digits and hyphens.

An org's login goes as it's written into the path of every request about it, so it's kept to what
can't change that path: treepos's own rule, not GitHub's, which may be narrower. A login GitHub
has no account for fails at plan, when it's first read.
"""

import re
from typing import Annotated

from pydantic import AfterValidator, WithJsonSchema

_LOGIN = re.compile(r"[A-Za-z0-9-]+")


def login(text: str) -> str:
    """`text`, if it's a login; a `ValueError` if not."""
    if not _LOGIN.fullmatch(text):
        raise ValueError(f"{text!r} isn't a GitHub login: letters, digits and hyphens")
    return text


def same_login(one: str, other: str) -> bool:
    """Whether two logins name one account, as GitHub compares them: ignoring case (unverified)."""
    return one.lower() == other.lower()


type Login = Annotated[
    str,
    AfterValidator(login),
    WithJsonSchema({"type": "string", "pattern": f"^{_LOGIN.pattern}$"}),
]
