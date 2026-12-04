"""`repository_config`: every setting of a repo but its name, and the repos and teams it declares.

It's a node when it declares repos or teams, or a ref brings it in from a file of its own;
otherwise it's content of the node whose file holds it.
"""

from treepos.framework.kind import Kind, Role, Version
from treepos.kinds.repository_config.spec import RepositoryConfigSpec, declares
from treepos.kinds.repository_config.spec_0_1 import RepositoryConfigSpec0_1, from_0_1
from treepos.kinds.repository_config.tree_check import tree_check

REPOSITORY_CONFIG = Kind(
    name="repository_config",
    role=Role.OBJECT,
    model=RepositoryConfigSpec,
    node_when=declares,
    versions=(
        Version(
            line="0.1",
            spec=RepositoryConfigSpec0_1,
            to_model=from_0_1,
            accepts={"teams": {"team": ("0.1",)}, "repositories": {"repository": ("0.1",)}},
        ),
        Version(
            line="0.2",
            spec=RepositoryConfigSpec,
            accepts={
                "teams": {"team": ("0.1",)},
                "repositories": {"repository": ("0.1", "0.2")},
            },
        ),
    ),
    tree_check=tree_check,
)
