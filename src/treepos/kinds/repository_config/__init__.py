"""`repository_config`: every setting of a repo but its name, and the repos and teams it declares.

It's a node when it declares repos or teams, or a ref brings it in from a file of its own;
otherwise it's content of the node whose file holds it.
"""

from treepos.framework.kind import Kind, Role, Version
from treepos.kinds.repository_config import spec_0_1, spec_0_2
from treepos.kinds.repository_config.model import RepositoryConfig, declares
from treepos.kinds.repository_config.tree_check import tree_check

REPOSITORY_CONFIG = Kind(
    name="repository_config",
    role=Role.OBJECT,
    model=RepositoryConfig,
    node_when=declares,
    versions=(
        Version(
            line="0.1",
            spec=spec_0_1.RepositoryConfigSpec0_1,
            to_model=spec_0_1.to_model,
            accepts={"teams": {"team": ("0.1",)}, "repositories": {"repository": ("0.1",)}},
        ),
        Version(
            line="0.2",
            spec=spec_0_2.RepositoryConfigSpec0_2,
            to_model=spec_0_2.to_model,
            accepts={
                "teams": {"team": ("0.1",)},
                "repositories": {"repository": ("0.1", "0.2")},
            },
        ),
    ),
    tree_check=tree_check,
)
