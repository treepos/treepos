"""`ref`: a value written elsewhere, which a ref brings in where it stands."""

from treepos.framework.kind import Kind, Role
from treepos.kinds.ref.spec import RefSpec

REF = Kind(
    name="ref",
    role=Role.CONTRACT,
    spec=RefSpec,
)
