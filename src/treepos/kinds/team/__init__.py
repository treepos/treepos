"""`team`: a GitHub team, its members and the access it holds."""

from treepos.framework.kind import Kind, Role, Version
from treepos.kinds.team.desired import desired
from treepos.kinds.team.spec_0_1 import TeamSpec0_1
from treepos.kinds.team.tree_check import tree_check

TEAM = Kind(
    name="team",
    role=Role.OBJECT,
    model=TeamSpec0_1,
    versions=(
        Version(
            line="0.1", spec=TeamSpec0_1, accepts={"github.members": {"member_source": ("0.1",)}}
        ),
    ),
    tree_check=tree_check,
    desired=desired,
)
