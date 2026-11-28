"""The placing a tree reads and declares its repos with: its ID, and the node ID of the org its
repos are in, which is the top node's while the top is the org."""

from treepos.framework.identity import Identity
from treepos.github.repository.model import Placing


def placing(identity: Identity) -> Placing:
    return Placing(identity.tree, identity.node_id(identity.top))
