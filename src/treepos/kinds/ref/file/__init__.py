"""`ref/file`: a value kept in another file of the same repo."""

from treepos.framework.kind import Kind, Role
from treepos.kinds.ref.file.locate import locate
from treepos.kinds.ref.file.spec import RefFileSpec

REF_FILE = Kind(
    name="ref/file",
    role=Role.REF,
    spec=RefFileSpec,
    locate=locate,
)
