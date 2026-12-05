"""`revision/branch`: a ref follows a branch, reading the commit it points at each build."""

from treepos.framework.kind import Kind, Role
from treepos.kinds.revision.branch.spec import BranchSpec

REVISION_BRANCH = Kind(
    name="revision/branch",
    role=Role.VALUE,
    spec=BranchSpec,
)
