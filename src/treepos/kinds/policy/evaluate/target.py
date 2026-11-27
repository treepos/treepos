"""The object a rule is checked against: its kind, handle, version, depth below the policy's
child, the fields its own content writes, and its values as it ends up."""

from dataclasses import dataclass
from typing import Any

from treepos.framework.built import Built
from treepos.framework.patterns.field_path import Concrete
from treepos.kinds.policy.evaluate.values import written


@dataclass(frozen=True)
class Target:
    built: Built
    depth: int  # nodes below the policy's child

    @property
    def kind(self) -> str:
        return self.built.placed.definition.name

    @property
    def handle(self) -> str | None:
        return self.built.placed.handle

    @property
    def version(self) -> str:
        return str(self.built.placed.version)

    @property
    def spec(self) -> Any:
        return self.built.placed.spec

    def written(self) -> tuple[Concrete, ...]:
        return written(self.spec)
