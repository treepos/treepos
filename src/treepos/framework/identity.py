"""A tree's identity on GitHub: its runner repo's ID, which its marks name it by, and its top
node, whose node ID that ID is too.

A node's ID is the top node's for the top, and its parent's and its handle below, such as
`812044/platform`. A node backed by a repo of its own is that repo's ID instead, which only GitHub
knows: those come with nested repo nodes.
"""

from __future__ import annotations

from dataclasses import dataclass

from treepos.core.paths import NodePath


@dataclass(frozen=True)
class Identity:
    tree: str  # the runner repo's numeric ID, as marks write it
    top: NodePath

    @classmethod
    def of(cls, runner_repo: int, top: NodePath) -> Identity:
        """The identity of the tree whose runner repo has the ID `runner_repo`."""
        return cls(str(runner_repo), top)

    def is_runner_repo(self, repo_id: int | None) -> bool:
        return repo_id is not None and str(repo_id) == self.tree

    def node_id(self, node: NodePath) -> str:
        """The ID of `node`, at or below the top."""
        parts, top = node.handles, self.top.handles
        if parts[: len(top)] != top:
            raise ValueError(f"node {node} isn't at or below the top, {self.top}")
        return "/".join((self.tree, *parts[len(top) :]))
