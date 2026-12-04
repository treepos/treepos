"""`revision/branch` 0.1: the commit a branch points at when the build reads it."""

import re
from typing import Annotated

from pydantic import AfterValidator

from treepos.core.files import Branch, Revision
from treepos.kinds.revision.spec_0_1 import RevisionSpec0_1

_NOT_IN_A_BRANCH = re.compile(r"[\x00-\x20\x7f~^:?*\[\\]|\.\.|@\{")


def _branch_name(name: str) -> str:
    """A Git branch name, never a pattern, as `git check-ref-format --branch` allows one."""
    parts = name.split("/")
    if (
        _NOT_IN_A_BRANCH.search(name)
        or name.startswith("-")
        or name.endswith(".")
        or name in ("@", "HEAD")
        or any(not part or part.startswith(".") or part.endswith(".lock") for part in parts)
    ):
        raise ValueError(f"{name!r} isn't a branch name")
    return name


type BranchName = Annotated[str, AfterValidator(_branch_name)]


class BranchSpec0_1(RevisionSpec0_1):
    name: BranchName

    def revision(self) -> Revision:
        return Branch(self.name)
