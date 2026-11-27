"""The built tree: each object, the node it belongs to, and the objects written inside it."""

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

from treepos.core.files import FileAt
from treepos.core.paths import FieldPath, NodePath
from treepos.framework.placed import Placed


@dataclass(frozen=True)
class Child:
    at: FieldPath  # the field of its holder's model that holds it
    built: Built


@dataclass(frozen=True)
class Built:
    placed: Placed[Any]
    node: NodePath  # the node it is, or the node it's part of
    children: tuple[Child, ...] = ()
    # Where it was written, so a finding made once the tree is built can say so:
    at: FieldPath = field(default_factory=FieldPath)  # its place in its file
    file_node: NodePath = field(default_factory=NodePath)  # the node its file is an input of
    file: FileAt | None = None
    lines: Mapping[str, int] = field(default_factory=dict[str, int])  # its file's, by pointer
    # The pass-throughs standing in its place, such as policies, outermost first: each one's
    # node is the node whose content holds it.
    wrapped_by: tuple[Built, ...] = ()

    def child(self, at: FieldPath) -> Built | None:
        """The object held at `at` in this one's model, if it was built."""
        return next((c.built for c in self.children if c.at == at), None)
