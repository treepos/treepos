"""A repo's marks: the custom properties treepos sets on each repo it manages, naming what declares
the repo, its handle, and whether it's managed or removed.

Their names, format and statuses are named once, in `github/values/marks.py`, which the org's
definitions share.
`treepos_owner` is the repo's owner, as `owner.py` reads and writes it; `treepos_handle` the
object's handle; `treepos_status` `managed` or `removed`; and `treepos_marks` the format, `1`. A
repo with none of them is unmarked; one with some, or values that don't parse at the format
`treepos_marks` names, is unreadable, never unmarked: input that can't be read is never read as
empty (I6).
"""

from collections.abc import Mapping
from dataclasses import dataclass

from treepos.github.repository.owner import Owner, parse, value_of
from treepos.github.values.marks import (
    FORMAT,
    HANDLE,
    MANAGED,
    MARKS,
    OWNER,
    PROPERTIES,
    STATUS,
    STATUSES,
    Status,
)


class UnreadableMarks(ValueError):
    """A repo's marks that are there but can't be read, which holds what they could cover."""


@dataclass(frozen=True)
class Marks:
    owner: Owner | None  # none until the plan works out whose it is (`own.py`)
    handle: str
    status: Status = MANAGED

    def values(self) -> dict[str, str]:
        """The marks as GitHub's custom property values, or a `ValueError` while their owner is
        pending or isn't worked out, which has none."""
        return {
            OWNER: value_of(self._owner()),
            HANDLE: self.handle,
            STATUS: self.status,
            MARKS: FORMAT,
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
    if (written := values.get(MARKS)) != FORMAT:
        raise UnreadableMarks(
            f"the marks are in format {written!r}, which this engine doesn't read"
        )
    owner, handle = (values.get(p) for p in (OWNER, HANDLE))
    written_status = values.get(STATUS)
    status: Status | None = next((s for s in STATUSES if s == written_status), None)
    if not (owner and handle) or status is None:
        raise UnreadableMarks("the marks are missing a value, or hold one they can't")
    try:
        return Marks(parse(owner), handle, status)
    except ValueError as error:
        raise UnreadableMarks(str(error)) from error
