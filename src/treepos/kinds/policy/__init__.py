"""`policy`: a pass-through that stands in place of any child, and bounds what's written in it."""

from treepos.framework.kind import Kind, Role, Version
from treepos.kinds.policy.admits import admits
from treepos.kinds.policy.bounds import bounds
from treepos.kinds.policy.spec_0_1 import PolicySpec0_1
from treepos.kinds.policy.subtree import subtree_bounds
from treepos.kinds.policy.tree_check import tree_check

POLICY = Kind(
    name="policy",
    role=Role.PASS_THROUGH,
    model=PolicySpec0_1,
    versions=(Version(line="0.1", spec=PolicySpec0_1),),
    bounds=bounds,
    tree_check=tree_check,
    subtree_bounds=subtree_bounds,
    admits=admits,
)
