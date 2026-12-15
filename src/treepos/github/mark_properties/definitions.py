"""How the org defines each mark property: the owner and handle as strings, the status and
the format each a single select, none required or with a default, and set only by org actors, so
repo admins can't. A definition treepos reads otherwise was changed by hand.
"""

from treepos.github.mark_properties.model import Definition
from treepos.github.values.marks import FORMAT, HANDLE, MARKS, OWNER, STATUS, STATUSES

DEFINITIONS = (
    Definition(OWNER, "string"),
    Definition(HANDLE, "string"),
    Definition(STATUS, "single_select", tuple(STATUSES)),
    Definition(MARKS, "single_select", (FORMAT,)),
)
