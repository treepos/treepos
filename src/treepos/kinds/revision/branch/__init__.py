"""`revision/branch`: a ref follows a branch, reading the commit it points at each time the tree is
built."""

from treepos.framework.kind import Kind, Role
from treepos.kinds.revision.branch.spec import BranchSpec

REVISION_BRANCH = Kind(
    name="revision/branch",
    role=Role.VALUE,
    spec=BranchSpec,
)
