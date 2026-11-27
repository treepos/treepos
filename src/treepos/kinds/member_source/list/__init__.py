"""`member_source/list`: a team's members written out by handle, which treepos owns."""

from treepos.framework.kind import Kind, Role, Version
from treepos.kinds.member_source.list.spec import ListSpec
from treepos.kinds.member_source.list.tree_check import tree_check

MEMBER_SOURCE_LIST = Kind(
    name="member_source/list",
    role=Role.VALUE,
    model=ListSpec,
    versions=(Version(line="0.1", spec=ListSpec, contract="0.1"),),
    tree_check=tree_check,
)
