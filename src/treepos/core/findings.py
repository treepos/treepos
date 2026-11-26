"""A finding: what a phase found, about which node, and where in the object.

A phase never sets a finding's level: its code says the default, and the runner's `checks` may
change it later.
"""

from collections.abc import Mapping
from dataclasses import dataclass, field

from treepos.core.codes import Code
from treepos.core.paths import FieldPath, NodePath


@dataclass(frozen=True)
class Finding:
    """What a phase found. Its summary never gives the field's path: `at` holds it."""

    code: Code
    node: NodePath
    params: Mapping[str, str] = field(default_factory=dict[str, str])
    at: FieldPath | None = None  # the field it's about, within the object

    @property
    def summary(self) -> str:
        return self.code.info.summary.format_map(self.params)
