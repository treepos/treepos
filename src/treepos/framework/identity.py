"""A tree's identity on GitHub: the ID its runner object declares, which its marks name it by, and
its top node, whose node ID that ID is too.

A node's ID fits in one mark at any depth. The top's is the tree's ID; one below is the tree's ID,
`/`, and a hash of its handles from the top down: SHA-256 of them joined by `/`, its first 16
characters in lowercase base32. A tree's ID is at most 58 characters, so that's at most 75, a
custom property value's limit. A node backed by a repo of its own is that repo's ID instead, with
the hash counted from it, which only GitHub knows: those come with nested repo nodes.
"""

import base64
import hashlib
from dataclasses import dataclass

from treepos.core.paths import NodePath

HASHED = 16  # characters of a node's hash in its ID: 80 bits


@dataclass(frozen=True)
class Identity:
    tree: str  # the tree's ID, as the runner object declares it and marks write it
    top: NodePath

    def node_id(self, node: NodePath) -> str:
        """The ID of `node`, at or below the top."""
        parts, top = node.handles, self.top.handles
        if parts[: len(top)] != top:
            raise ValueError(f"node {node} isn't at or below the top, {self.top}")
        below = parts[len(top) :]
        return self.tree if not below else f"{self.tree}/{_hashed(below)}"


def _hashed(handles: tuple[str, ...]) -> str:
    digest = hashlib.sha256("/".join(handles).encode()).digest()
    return base64.b32encode(digest).decode().lower()[:HASHED]
