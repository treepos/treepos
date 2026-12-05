"""`revision/commit`: a ref pinned to one commit."""

from treepos.framework.kind import Kind, Role
from treepos.kinds.revision.commit.spec import CommitSpec

REVISION_COMMIT = Kind(
    name="revision/commit",
    role=Role.VALUE,
    spec=CommitSpec,
)
