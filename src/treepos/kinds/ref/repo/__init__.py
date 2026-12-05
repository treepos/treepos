"""`ref/repo`: a value kept in another repo, or in this one at another revision."""

from treepos.framework.kind import Kind, Role
from treepos.kinds.ref.repo.locate import locate
from treepos.kinds.ref.repo.spec import RefRepoSpec

REF_REPO = Kind(
    name="ref/repo",
    role=Role.REF,
    spec=RefRepoSpec,
    locate=locate,
)
