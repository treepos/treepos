"""`member_source/list`: a team's members written out by handle, which treepos owns."""

from treepos.framework.kind import Kind, Role, Version
from treepos.kinds.member_source.list.spec_0_1 import ListSpec0_1
from treepos.kinds.member_source.list.tree_check import tree_check

MEMBER_SOURCE_LIST = Kind(
    name="member_source/list",
    role=Role.VALUE,
    model=ListSpec0_1,
    versions=(Version(line="0.1", spec=ListSpec0_1, contract="0.1"),),
    tree_check=tree_check,
)
