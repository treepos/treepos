"""Node IDs: two nodes whose hashes are the same are both errors, as a repo's marks couldn't say
which of them declares it."""

from collections.abc import Sequence
from typing import Any

from treepos.core.codes import Code
from treepos.core.findings import Finding
from treepos.core.paths import NodePath
from treepos.framework.identity import Identity
from treepos.framework.tree import Wanted


def node_ids_clash(wanted: Sequence[Wanted[Any]], identity: Identity) -> tuple[Finding, ...]:
    """An error for each node declaring something in `wanted` that shares its ID with another."""
    sharing: dict[str, list[NodePath]] = {}
    for node in dict.fromkeys(w.node for w in wanted):
        sharing.setdefault(identity.node_id(node), []).append(node)
    return tuple(
        Finding(Code.NODE_IDS_CLASH, node, {"other": ", ".join(str(n) for n in nodes if n != node)})
        for nodes in sharing.values()
        if len(nodes) > 1
        for node in nodes
    )
