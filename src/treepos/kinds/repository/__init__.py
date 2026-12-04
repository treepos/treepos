"""`repository`: a repo's existence in the tree, its GitHub name, and its config."""

from treepos.framework.kind import Kind, Role, Version
from treepos.kinds.repository.desired import desired
from treepos.kinds.repository.spec_0_1 import RepositorySpec0_1
from treepos.kinds.repository.tree_check import tree_check

REPOSITORY = Kind(
    name="repository",
    role=Role.OBJECT,
    model=RepositorySpec0_1,
    versions=(
        Version(
            line="0.1",
            spec=RepositorySpec0_1,
            accepts={"config": {"repository_config": ("0.1",)}},
        ),
        Version(  # takes repository_config 0.2, with its provider settings
            line="0.2",
            spec=RepositorySpec0_1,
            accepts={"config": {"repository_config": ("0.1", "0.2")}},
        ),
    ),
    tree_check=tree_check,
    desired=desired,
)
