"""`revision`: which version of a repo a ref reads, following a branch or pinned to a commit."""

from treepos.framework.kind import Kind, Role, Version
from treepos.kinds.revision.spec import RevisionSpec

REVISION = Kind(
    name="revision",
    role=Role.CONTRACT,
    model=RevisionSpec,
    versions=(Version(line="0.1", spec=RevisionSpec),),
)
