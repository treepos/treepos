"""`ref`: a value written elsewhere, which a ref brings in where it stands."""

from treepos.framework.kind import Kind, Role, Version
from treepos.kinds.ref.spec import RefSpec

REF = Kind(
    name="ref",
    role=Role.CONTRACT,
    model=RefSpec,
    versions=(Version(line="0.1", spec=RefSpec, accepts={"renderer": {"renderer": ("0.1",)}}),),
)
