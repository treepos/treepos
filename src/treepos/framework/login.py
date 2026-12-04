"""A GitHub login: an account's or an org's name on its host, letters, digits and hyphens.

GitHub's exact rules aren't recorded, so this is unverified.
"""

import re
from typing import Annotated

from pydantic import AfterValidator, WithJsonSchema

_LOGIN = re.compile(r"[A-Za-z0-9-]+")


def _login(login: str) -> str:
    if not _LOGIN.fullmatch(login):
        raise ValueError(f"{login!r} isn't a GitHub login: letters, digits and hyphens")
    return login


type Login = Annotated[
    str,
    AfterValidator(_login),
    WithJsonSchema({"type": "string", "pattern": f"^{_LOGIN.pattern}$"}),
]
