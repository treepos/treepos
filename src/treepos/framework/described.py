"""An operation as a plan writes it: what it does, to which object, expecting what, and what it
changes.
"""

from collections.abc import Mapping
from dataclasses import dataclass

from treepos.core.json import JSON


@dataclass(frozen=True)
class Described:
    op: str  # such as create, update or delete
    target: Mapping[str, JSON]  # its kind, and how GitHub names the object
    preconditions: Mapping[str, JSON]  # what apply checks is still live before it writes
    changes: Mapping[str, JSON]
