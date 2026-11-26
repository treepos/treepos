"""`revision/commit`: a ref pinned to one commit."""

from treepos.framework.kind import Kind, Role, Version
from treepos.kinds.revision.commit.spec import CommitSpec

REVISION_COMMIT = Kind(
    name="revision/commit",
    role=Role.VALUE,
    model=CommitSpec,
    versions=(Version(line="0.1", spec=CommitSpec, contract="0.1"),),
)
