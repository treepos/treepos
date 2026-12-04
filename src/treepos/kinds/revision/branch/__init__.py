"""`revision/branch`: a ref follows a branch, reading the commit it points at each build."""

from treepos.framework.kind import Kind, Role, Version
from treepos.kinds.revision.branch.spec_0_1 import BranchSpec0_1

REVISION_BRANCH = Kind(
    name="revision/branch",
    role=Role.VALUE,
    model=BranchSpec0_1,
    versions=(Version(line="0.1", spec=BranchSpec0_1, contract="0.1"),),
)
