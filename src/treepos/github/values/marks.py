"""The marks' form: the custom properties treepos sets on each repo it manages, each named once, as
a repo writes them and the org defines them.

`treepos_tree` is the tree's ID, `treepos_owner` what in it declares the repo, `treepos_handle` the
repo's handle, `treepos_status` `managed` or `removed`, and `treepos_marks` the format the others
are written in.
"""

from typing import Literal, get_args

TREE = "treepos_tree"
OWNER = "treepos_owner"
HANDLE = "treepos_handle"
STATUS = "treepos_status"
MARKS = "treepos_marks"
PROPERTIES = (TREE, OWNER, HANDLE, STATUS, MARKS)

type Status = Literal["managed", "removed"]
STATUSES: tuple[Status, ...] = get_args(Status.__value__)
MANAGED: Status = "managed"
REMOVED: Status = "removed"

FORMAT = "1"  # the value of `treepos_marks`
