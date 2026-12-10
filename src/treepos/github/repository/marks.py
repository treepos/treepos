"""A repo's marks: the custom properties treepos sets on each repo it manages, naming the tree, what
in it declares the repo, and whether it's managed or removed.

`treepos_tree` is the tree's ID, as its runner object declares it; `treepos_owner` its owner, as
`owner.py` reads and writes it; `treepos_handle` the object's
handle; `treepos_status` `managed` or `removed`; and `treepos_marks` the format, `1`. A repo with
none of them is marked by no tree; one with some, or values that don't parse at the format
`treepos_marks` names, is unreadable, never unmarked: input that can't be read is never read as
empty (I6).
"""

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Literal, get_args

from treepos.github.repository.owner import Owner, parse, value_of

type Status = Literal["managed", "removed"]
STATUSES: tuple[Status, ...] = get_args(Status.__value__)

FORMAT = "1"
PROPERTIES = ("treepos_tree", "treepos_owner", "treepos_handle", "treepos_status", "treepos_marks")


class UnreadableMarks(ValueError):
    """A repo's marks that are there but can't be read, which holds what they could cover."""


@dataclass(frozen=True)
class Marks:
    tree: str
    owner: Owner | None  # none until the plan works out whose it is (`own.py`)
    handle: str
    status: Status = "managed"

    def values(self) -> dict[str, str]:
        """The marks as GitHub's custom property values, or a `ValueError` while their owner is
        pending or isn't worked out, which has none."""
        return {
            "treepos_tree": self.tree,
            "treepos_owner": value_of(self._owner()),
            "treepos_handle": self.handle,
            "treepos_status": self.status,
            "treepos_marks": FORMAT,
        }

    def _owner(self) -> Owner:
        if self.owner is None:
            raise ValueError(f"repo {self.handle}'s owner isn't worked out yet")
        return self.owner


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
    try:
        return Marks(tree, parse(owner), handle, status)
    except ValueError as error:
        raise UnreadableMarks(str(error)) from error
