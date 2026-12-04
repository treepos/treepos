"""`ref`: a value written elsewhere, which a ref brings in where it stands."""

from treepos.framework.kind import Kind, Role, Version
from treepos.kinds.ref.spec_0_1 import RefSpec0_1

REF = Kind(
    name="ref",
    role=Role.CONTRACT,
    model=RefSpec0_1,
    versions=(Version(line="0.1", spec=RefSpec0_1, accepts={"renderer": {"renderer": ("0.1",)}}),),
)
