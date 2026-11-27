"""`ref/file`: a value kept in another file of the same repo."""

from treepos.framework.kind import Kind, Role, Version
from treepos.kinds.ref.file.locate import locate
from treepos.kinds.ref.file.spec import RefFileSpec

REF_FILE = Kind(
    name="ref/file",
    role=Role.REF,
    model=RefFileSpec,
    versions=(
        Version(
            line="0.1",
            spec=RefFileSpec,
            contract="0.1",
            accepts={"renderer": {"renderer": ("0.1",)}},
        ),
    ),
    locate=locate,
)
