"""`ref/file`: a value kept in another file of the same repo."""

from treepos.framework.kind import Kind, Role, Version
from treepos.kinds.ref.file.locate import locate
from treepos.kinds.ref.file.spec_0_1 import RefFileSpec0_1

REF_FILE = Kind(
    name="ref/file",
    role=Role.REF,
    model=RefFileSpec0_1,
    versions=(
        Version(
            line="0.1",
            spec=RefFileSpec0_1,
            contract="0.1",
        ),
    ),
    locate=locate,
)
