"""The object a rule is checked against: its kind, handle or key, depth below the policy's
child, the fields its own content writes, and its values as it ends up. An entry has no handle a
rule matches, its own being a label, and is matched by its key; its holder's grant on the list it's
in opens it."""

from collections.abc import Sequence
from dataclasses import dataclass
from functools import cached_property
from typing import Any

from treepos.framework.bounded import Holding
from treepos.framework.built import Built
from treepos.framework.placed import Placed
from treepos.kinds.policy.evaluate.values import dumped, written
from treepos.kinds.policy.patterns.field_path import Concrete


@dataclass(frozen=True)
class Target:
    placed: Placed[Any]
    depth: int  # nodes below the policy's child
    holder: Target | None = None  # for an entry, what holds it, where its grant opens it
    held_in: Concrete = ()  # for an entry, the path of its list in its holder's spec

    @property
    def kind(self) -> str:
        return self.placed.definition.name

    @property
    def handle(self) -> str | None:
        return None if self.placed.definition.kind.key is not None else self.placed.handle

    @property
    def key(self) -> str | None:
        """An entry's key, as its kind compares keys; none for anything else."""
        kind = self.placed.definition.kind
        return None if kind.key is None else kind.compared(kind.key(self.placed.spec))

    def compared(self, key: str) -> str:
        """`key`, as the kind compares keys."""
        return self.placed.definition.kind.compared(key)

    @property
    def spec(self) -> Any:
        return self.placed.spec

    def written(self) -> tuple[Concrete, ...]:
        return written(self.spec)

    @cached_property
    def values(self) -> dict[str, Any]:
        """What a `when` of a rule's `match` or `exclude` reads: every field's value, written or
        its kind's default, on the object as the caller has it, as written or with the policies'
        defaults filled (`matches.py`)."""
        return dumped(self.spec)


def target_of(
    placed: Placed[Any], depth: int, holders: Sequence[Holding], wrapper: Built
) -> Target:
    """The object at `depth`, as the pass-through `wrapper` takes it: an entry with its holder,
    whose grant on the list opens it, where `wrapper` stands above the holder; and otherwise, as
    inside the list the holder is beyond its scope, as any object."""
    if placed.definition.kind.key is None or not holders:
        return Target(placed, depth)
    *outer, holding = holders
    if not any(above is wrapper for above in holding.above):
        return Target(placed, depth)
    holder = target_of(holding.placed, depth, outer, wrapper)
    return Target(placed, depth, holder, holding.field)
