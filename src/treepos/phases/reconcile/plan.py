"""A plan: the operations that make GitHub match the tree, in the order they're applied."""

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

from treepos.core.codes import Code
from treepos.core.paths import NodePath


@dataclass(frozen=True)
class Planned:
    type: str  # the object type's name
    operation: Any  # one of that type's operations
    # The earlier operations in the plan it waits for, by position.
    needs: tuple[int, ...] = ()
    # Whether its object is as the plan's starting state holds it, so its precondition can be
    # checked there: not where an earlier operation of the plan moves or makes it.
    verified: bool = True


@dataclass(frozen=True)
class Plan:
    org: str
    operations: tuple[Planned, ...]
    held: Mapping[NodePath, tuple[Code, ...]] = field(
        default_factory=dict[NodePath, tuple[Code, ...]]
    )


def operation_id(position: int) -> int:
    """An operation's ID in the plan, from its position: the first is 1."""
    return position + 1
