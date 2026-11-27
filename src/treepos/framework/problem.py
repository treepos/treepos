"""A problem a part finds with its own object: a finding the phase places in the tree."""

from collections.abc import Mapping
from dataclasses import dataclass, field

from treepos.core.codes import Code
from treepos.core.paths import FieldPath


@dataclass(frozen=True)
class Problem:
    code: Code
    params: Mapping[str, str] = field(default_factory=dict[str, str])
    at: FieldPath = field(default_factory=FieldPath)  # within the object: `spec.github.parent`
