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

from treepos.github.repository.owner import Owner, parse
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


def marks_of(values: Mapping[str, str | tuple[str, ...]]) -> Marks | None:
    """A repo's marks from its custom property values, which may hold others: none if it has
    none of them, and an `UnreadableMarks` if it has some it can't read at its format."""
    marked = {k: v for k, v in values.items() if k in PROPERTIES}
    if not marked:
        return None
    if several := sorted(k for k, v in marked.items() if not isinstance(v, str)):
        raise UnreadableMarks(f"{', '.join(several)} hold several values")
    if (written := marked.get(MARKS)) != FORMAT:
        raise UnreadableMarks(
            f"the marks are in format {written!r}, which this engine doesn't read"
        )
    owner, handle = (marked.get(p) for p in (OWNER, HANDLE))
    written_status = marked.get(STATUS)
    status: Status | None = next((s for s in STATUSES if s == written_status), None)
    if (
        not (isinstance(owner, str) and isinstance(handle, str) and owner and handle)
        or status is None
    ):
        raise UnreadableMarks("the marks are missing a value, or hold one they can't")
    try:
        return Marks(parse(owner), handle, status)
    except ValueError as error:
        raise UnreadableMarks(str(error)) from error
