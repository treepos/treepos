"""An object that passed validation, read into its kind's spec."""

from dataclasses import dataclass

from treepos.framework.kind import KindDef
from treepos.framework.spec import Spec


@dataclass(frozen=True)
class Placed[M: Spec]:
    definition: KindDef[M]
    handle: str | None
    description: str | None
    spec: M
