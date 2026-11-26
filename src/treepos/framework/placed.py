"""An object that passed validation, read into its kind's model."""

from dataclasses import dataclass

from treepos.core.versions import SemVer
from treepos.framework.kind import KindDef
from treepos.framework.spec import Spec


@dataclass(frozen=True)
class Placed[M: Spec]:
    definition: KindDef[M]
    version: SemVer
    handle: str | None
    description: str | None
    spec: M
