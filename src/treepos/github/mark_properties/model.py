"""treepos's mark properties, as an org defines them: the definitions it lists.

As an adapter reads them they're every definition the org lists, as GitHub shows each. Read as the
type says (`as_read`), they're none, or exactly the ones treepos wants, so an org that defines
some of them, or otherwise, is never read as defining none.

Once defined they're never taken away: removing them would clear every repo's marks.
"""

from dataclasses import dataclass
from typing import Literal

type ValueType = Literal["string", "single_select", "multi_select", "true_false", "url"]

ADDRESS = "treepos"  # the one set an org has


@dataclass(frozen=True)
class Definition:
    """A custom property's definition, as GitHub lists one."""

    name: str
    value_type: ValueType
    allowed_values: tuple[str, ...] | None = None  # a single select's
    values_editable_by: str | None = "org_actors"  # none where GitHub doesn't say
    required: bool | None = False  # none where GitHub doesn't say
    default_value: str | None = None


@dataclass(frozen=True)
class MarkProperties:
    defined: tuple[Definition, ...] = ()
