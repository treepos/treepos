"""`ref/repo`: a value kept in another repo, or in this one at another revision."""

from treepos.framework.kind import Kind, Role, Version
from treepos.kinds.ref.repo.locate import locate
from treepos.kinds.ref.repo.spec_0_1 import RefRepoSpec0_1

REF_REPO = Kind(
    name="ref/repo",
    role=Role.REF,
    model=RefRepoSpec0_1,
    versions=(
        Version(
            line="0.1",
            spec=RefRepoSpec0_1,
            contract="0.1",
            accepts={"at": {"revision": ("0.1",)}},
        ),
    ),
    locate=locate,
)
