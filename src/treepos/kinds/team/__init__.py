"""`team`: a GitHub team, its members and the access it holds."""

from treepos.framework.kind import Kind, Role
from treepos.kinds.team.desired import desired
from treepos.kinds.team.spec import TeamSpec
from treepos.kinds.team.tree_check import tree_check

TEAM = Kind(
    name="team",
    role=Role.OBJECT,
    spec=TeamSpec,
    tree_check=tree_check,
    desired=desired,
)
