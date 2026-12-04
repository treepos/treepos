"""`revision/commit` 0.1: one commit, pinned by its full SHA."""

import re
from typing import Annotated

from pydantic import AfterValidator, WithJsonSchema

from treepos.core.files import Commit, Revision
from treepos.kinds.revision.spec_0_1 import RevisionSpec0_1

_SHA = re.compile(r"[0-9a-f]{40}")


def _sha(sha: str) -> str:
    if not _SHA.fullmatch(sha):
        raise ValueError(
            f"{sha!r} isn't a full 40-character commit SHA: a short one can become ambiguous"
        )
    return sha


type Sha = Annotated[
    str, AfterValidator(_sha), WithJsonSchema({"type": "string", "pattern": f"^{_SHA.pattern}$"})
]


class CommitSpec0_1(RevisionSpec0_1):
    sha: Sha

    def revision(self) -> Revision:
        return Commit(self.sha)
