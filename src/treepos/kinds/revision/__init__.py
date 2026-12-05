"""`revision`: which version of a repo a ref reads, following a branch or pinned to a commit."""

from treepos.framework.kind import Kind, Role
from treepos.kinds.revision.spec import RevisionSpec

REVISION = Kind(
    name="revision",
    role=Role.CONTRACT,
    spec=RevisionSpec,
)
