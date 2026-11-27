"""The node a ref's file is the input of: a child node's, when every kind its field holds is a
node kind, so the file is that node's entry; otherwise the node of the file the ref is in."""

from treepos.core.paths import NodePath
from treepos.framework.catalogue import Catalogue
from treepos.framework.holds import Holds


def entry_node(
    catalogue: Catalogue, holds: Holds, handle: str, *, within: NodePath, otherwise: NodePath
) -> NodePath:
    child = all(k in catalogue and catalogue.is_node(k) for k in holds.kinds)
    return within.child(handle) if child else otherwise
