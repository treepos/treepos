"""The object a rule is checked against: its kind, handle, depth below the policy's
child, the fields its own content writes, and its values as it ends up."""

from dataclasses import dataclass
from typing import Any

from treepos.framework.placed import Placed
from treepos.kinds.policy.evaluate.values import written
from treepos.kinds.policy.patterns.field_path import Concrete


@dataclass(frozen=True)
class Target:
    placed: Placed[Any]
    depth: int  # nodes below the policy's child

    @property
    def kind(self) -> str:
        return self.placed.definition.name

    @property
    def handle(self) -> str | None:
        return self.placed.handle

    @property
    def spec(self) -> Any:
        return self.placed.spec

    def written(self) -> tuple[Concrete, ...]:
        return written(self.spec)
