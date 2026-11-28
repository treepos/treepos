"""A tree's identity on GitHub: the ID its runner object declares, which its marks name it by, and
its top node, whose node ID that ID is too.

A node's ID is the top node's for the top, and its parent's and its handle below, such as
`812044/platform`. A node backed by a repo of its own is that repo's ID instead, which only GitHub
knows: those come with nested repo nodes.
"""

from dataclasses import dataclass

from treepos.core.paths import NodePath


@dataclass(frozen=True)
class Identity:
    tree: str  # the tree's ID, as the runner object declares it and marks write it
    top: NodePath

    def node_id(self, node: NodePath) -> str:
        """The ID of `node`, at or below the top."""
        parts, top = node.handles, self.top.handles
        if parts[: len(top)] != top:
            raise ValueError(f"node {node} isn't at or below the top, {self.top}")
        return "/".join((self.tree, *parts[len(top) :]))
