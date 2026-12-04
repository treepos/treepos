"""`revision/commit`: a ref pinned to one commit."""

from treepos.framework.kind import Kind, Role, Version
from treepos.kinds.revision.commit.spec_0_1 import CommitSpec0_1

REVISION_COMMIT = Kind(
    name="revision/commit",
    role=Role.VALUE,
    model=CommitSpec0_1,
    versions=(Version(line="0.1", spec=CommitSpec0_1, contract="0.1"),),
)
