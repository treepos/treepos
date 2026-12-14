"""A repo's name, in GitHub's syntax: ASCII letters, digits, `.`, `-` and `_`, at most 100, and
never `.` or `..`, nor ending `.git`, which GitHub strips. GitHub compares names ignoring case.
Its docs state no syntax; the sandbox tests (`tests/adapters/github_api/test_repos_sandbox.py`) show
it takes every name of this form and refuses or rewrites any other, so a name outside it is
refused, and GitHub never rewrites one.
"""

import re
from typing import Annotated

from pydantic import AfterValidator, WithJsonSchema

_NAME = re.compile(r"[A-Za-z0-9._-]{1,100}")


def repo_name(name: str) -> str:
    """`name`, if it's a repo's name; a `ValueError` if not."""
    if not _NAME.fullmatch(name) or name in (".", "..") or name.lower().endswith(".git"):
        raise ValueError(
            f"{name!r} isn't a repo name: ASCII letters, digits, ., - and _, at most 100,"
            " never . or .., nor ending .git"
        )
    return name


type RepoName = Annotated[
    str,
    AfterValidator(repo_name),
    WithJsonSchema({"type": "string", "pattern": f"^{_NAME.pattern}$"}),
]
