"""`team`: a GitHub team, its members and the access it holds."""

from treepos.framework.kind import Kind, Role, Version
from treepos.kinds.team.desired import desired
from treepos.kinds.team.spec import TeamSpec
from treepos.kinds.team.tree_check import tree_check

TEAM = Kind(
    name="team",
    role=Role.OBJECT,
    model=TeamSpec,
    versions=(
        Version(line="0.1", spec=TeamSpec, accepts={"github.members": {"member_source": ("0.1",)}}),
    ),
    tree_check=tree_check,
    desired=desired,
)
