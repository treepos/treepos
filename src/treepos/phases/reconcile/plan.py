"""A plan: the operations that make GitHub match the tree, in the order they're applied."""

from dataclasses import dataclass
from typing import Any

from treepos.core.paths import NodePath


@dataclass(frozen=True)
class Planned:
    type: str  # the object type's name
    operation: Any  # one of that type's operations
    node: NodePath | None  # the node that wants it; none for a removal, which nobody wants
    # The earlier operations in the plan it waits for, by position: one that fails skips it.
    needs: tuple[int, ...] = ()


@dataclass(frozen=True)
class Plan:
    org: str
    operations: tuple[Planned, ...]
