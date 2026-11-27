"""A finding: what a phase found, about which node, and where in the object.

A phase never sets a finding's level: its code says the default, and the runner's `checks` may
change it later.
"""

from collections.abc import Mapping
from dataclasses import dataclass, field

from treepos.core.codes import Code, Effect, Severity
from treepos.core.files import FileAt
from treepos.core.paths import FieldPath, NodePath


@dataclass(frozen=True)
class Finding:
    """What a phase found. Its summary never gives the field's path: `at` holds it."""

    code: Code
    node: NodePath
    params: Mapping[str, str] = field(default_factory=dict[str, str])
    at: FieldPath | None = None  # the field it's about, within the object
    file: FileAt | None = None  # the file it was written in, once one was read
    line: int | None = None  # its line in that file, as rendered

    @property
    def effect(self) -> Effect | None:
        """What it does to the run: its code's effect, only at error level, which `checks` may
        lower it from."""
        info = self.code.info
        return info.effect if info.severity is Severity.ERROR else None

    @property
    def summary(self) -> str:
        return self.code.info.summary.format_map(self.params)
