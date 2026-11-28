"""What a type says about how a wanted object is paired with a live one, beside the operations:
a warning for whoever reads the plan, such as a repo taken over by a claim."""

from collections.abc import Mapping
from dataclasses import dataclass, field

from treepos.core.codes import Code


@dataclass(frozen=True)
class Notice:
    code: Code
    params: Mapping[str, str] = field(default_factory=dict[str, str])
