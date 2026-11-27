"""`team`: a GitHub team, its members and the access it holds."""

from treepos.framework.kind import Kind, Role, Version
from treepos.kinds.team.spec import TeamSpec

TEAM = Kind(
    name="team",
    role=Role.OBJECT,
    model=TeamSpec,
    versions=(Version(line="0.1", spec=TeamSpec, accepts={"member_source": ("0.1",)}),),
)
