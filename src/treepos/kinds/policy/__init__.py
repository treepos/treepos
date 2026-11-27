"""`policy`: a pass-through that stands in place of any child, and bounds what's written in it."""

from treepos.framework.kind import Kind, Role, Version
from treepos.kinds.policy.bounds import bounds
from treepos.kinds.policy.spec import PolicySpec

POLICY = Kind(
    name="policy",
    role=Role.PASS_THROUGH,
    model=PolicySpec,
    versions=(Version(line="0.1", spec=PolicySpec),),
    bounds=bounds,
)
