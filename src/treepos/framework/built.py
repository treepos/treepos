"""The built tree: each object, the node it belongs to, and the objects written inside it."""

from dataclasses import dataclass
from typing import Any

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

    def child(self, at: FieldPath) -> Built | None:
        """The object held at `at` in this one's model, if it was built."""
        return next((c.built for c in self.children if c.at == at), None)
