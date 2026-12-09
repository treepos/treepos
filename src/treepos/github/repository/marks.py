"""A repo's marks: the custom properties treepos sets on each repo it manages, naming the tree, what
in it declares the repo, and whether it's managed or removed.

`treepos_tree` is the tree's ID, as its runner object declares it; `treepos_owner` GitHub's ID of
the repo whose config declares this one, or `org` for the org's own; `treepos_handle` the object's
handle; `treepos_status` `managed` or `removed`; and `treepos_marks` the format, `1`. A repo with
none of them is marked by no tree; one with some, or values that don't parse at the format
`treepos_marks` names, is unreadable, never unmarked: input that can't be read is never read as
empty (I6).
"""

import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Literal, get_args

type Status = Literal["managed", "removed"]
STATUSES: tuple[Status, ...] = get_args(Status.__value__)

FORMAT = "1"
ORG = "org"  # the owner of a repo the org's own config declares
OWNER = re.compile(f"{ORG}|[0-9]+")  # or else the ID of the repo whose config does
PROPERTIES = ("treepos_tree", "treepos_owner", "treepos_handle", "treepos_status", "treepos_marks")


class UnreadableMarks(ValueError):
    """A repo's marks that are there but can't be read, which holds what they could cover."""


@dataclass(frozen=True)
class Marks:
    tree: str
    owner: str | None  # the owning repo's ID, or `org`; none until the plan makes that repo
    handle: str
    status: Status = "managed"
    # The owning repo's name, which GitHub doesn't keep: for whoever reads the plan, and for the
    # writer to find its ID by once it's made.
    owner_name: str | None = field(default=None, compare=False)

    def values(self) -> dict[str, str]:
        """The marks as GitHub's custom property values."""
        if self.owner is None:
            raise ValueError(f"the owner, repo {self.owner_name}, has no ID until it's made")
        return {
            "treepos_tree": self.tree,
            "treepos_owner": self.owner,
            "treepos_handle": self.handle,
            "treepos_status": self.status,
            "treepos_marks": FORMAT,
        }


def marks_of(values: Mapping[str, str]) -> Marks | None:
    """A repo's marks from its custom property values: none if it has none of them, and an
    `UnreadableMarks` if it has some it can't read at its format."""
    if not any(p in values for p in PROPERTIES):
        return None
    if (written := values.get("treepos_marks")) != FORMAT:
        raise UnreadableMarks(
            f"the marks are in format {written!r}, which this engine doesn't read"
        )
    tree, owner, handle = (values.get(p) for p in PROPERTIES[:3])
    written_status = values.get("treepos_status")
    status: Status | None = next((s for s in STATUSES if s == written_status), None)
    if not (tree and owner and handle) or status is None:
        raise UnreadableMarks("the marks are missing a value, or hold one they can't")
    if not OWNER.fullmatch(owner):
        raise UnreadableMarks(f"the marks' owner is {owner!r}, neither a repo's ID nor {ORG!r}")
    return Marks(tree, owner, handle, status)
