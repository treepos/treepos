"""`ref/repo`: a value kept in another repo, or in this one at another revision."""

from treepos.framework.kind import Kind, Role, Version
from treepos.kinds.ref.repo.locate import locate
from treepos.kinds.ref.repo.spec import RefRepoSpec

REF_REPO = Kind(
    name="ref/repo",
    role=Role.REF,
    model=RefRepoSpec,
    versions=(
        Version(
            line="0.1",
            spec=RefRepoSpec,
            contract="0.1",
            accepts={"renderer": {"renderer": ("0.1",)}, "at": {"revision": ("0.1",)}},
        ),
    ),
    locate=locate,
)
