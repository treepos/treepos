"""`repository_config`: every setting of a repo but its name, and the repos and teams it declares.

It's a node when it declares repos or teams, or a ref brings it in from a file of its own;
otherwise it's content of the node whose file holds it.
"""

from treepos.framework.kind import Kind, Role
from treepos.kinds.repository_config.spec import RepositoryConfigSpec, declares
from treepos.kinds.repository_config.tree_check import tree_check

REPOSITORY_CONFIG = Kind(
    name="repository_config",
    role=Role.OBJECT,
    spec=RepositoryConfigSpec,
    node_when=declares,
    tree_check=tree_check,
)
