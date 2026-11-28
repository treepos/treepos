"""`repository`: a repo's existence in the tree, its GitHub name, and its config."""

from treepos.framework.kind import Kind, Role, Version
from treepos.kinds.repository.desired import desired
from treepos.kinds.repository.spec import RepositorySpec
from treepos.kinds.repository.tree_check import tree_check

REPOSITORY = Kind(
    name="repository",
    role=Role.OBJECT,
    model=RepositorySpec,
    versions=(
        Version(
            line="0.1",
            spec=RepositorySpec,
            accepts={"config": {"repository_config": ("0.1",)}},
        ),
    ),
    tree_check=tree_check,
    desired=desired,
)
