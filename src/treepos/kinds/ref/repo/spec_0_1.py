"""`ref/repo` 0.1: a file in a repo, from its root, at a revision."""

import re
from typing import Annotated

from pydantic import AfterValidator

from treepos.core.files import PathError, repo_path
from treepos.framework.holds import Held, Holds
from treepos.kinds.ref.spec_0_1 import RefSpec0_1

_OWNER = re.compile(r"[A-Za-z0-9-]+")
_NAME = re.compile(r"[A-Za-z0-9._-]{1,100}")


def _repo(text: str) -> str:
    """A repo's name in GitHub's syntax, or `owner/repo` where another owner's is meant."""
    owner, _, name = text.rpartition("/")
    if (
        (owner and not _OWNER.fullmatch(owner))
        or not _NAME.fullmatch(name)
        or name in (".", "..")
        or name.lower().endswith(".git")
    ):
        raise ValueError(f"{text!r} isn't a repo name, or owner/repo")
    return text


def _path(path: str) -> str:
    try:
        return repo_path(path)
    except PathError as error:
        raise ValueError(str(error)) from error


class RefRepoSpec0_1(RefSpec0_1):
    repo: Annotated[str, AfterValidator(_repo)]
    path: Annotated[str, AfterValidator(_path)]
    at: Annotated[Held, Holds("revision")]
