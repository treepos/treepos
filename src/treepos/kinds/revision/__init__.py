"""`revision`: which version of a repo a ref reads, following a branch or pinned to a commit."""

from treepos.framework.kind import Kind, Role, Version
from treepos.kinds.revision.spec_0_1 import RevisionSpec0_1

REVISION = Kind(
    name="revision",
    role=Role.CONTRACT,
    model=RevisionSpec0_1,
    versions=(Version(line="0.1", spec=RevisionSpec0_1),),
)
