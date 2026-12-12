"""How the org defines each mark property: the tree, owner and handle as strings, the status and
the format each a single select, none required or with a default, and set only by org actors, so
repo admins can't. A definition treepos reads otherwise was changed by hand.
"""

from dataclasses import dataclass

from treepos.github.values.marks import FORMAT, HANDLE, MARKS, OWNER, STATUS, STATUSES, TREE


@dataclass(frozen=True)
class Definition:
    name: str
    value_type: str  # string or single_select
    allowed_values: tuple[str, ...] | None = None  # a single select's
    values_editable_by: str | None = "org_actors"  # none where GitHub doesn't say
    required: bool | None = False  # none where GitHub doesn't say
    default_value: str | None = None


DEFINITIONS = (
    Definition(TREE, "string"),
    Definition(OWNER, "string"),
    Definition(HANDLE, "string"),
    Definition(STATUS, "single_select", tuple(STATUSES)),
    Definition(MARKS, "single_select", (FORMAT,)),
)
