"""The GitHub ports: a reader and a writer for each object type, filled in with its own types.

`Reader[Team]` reads an org's teams, and `Writer[TeamOperation]` runs one team operation, so a
phase names only these, never a team. Only apply is given writers.
"""

from collections.abc import Mapping
from typing import Protocol


class ReadError(Exception):
    """A read that failed: what it covers is unknown, never absent."""


class WriteRefused(Exception):
    """A write GitHub refused, and why."""


class Reader[M](Protocol):
    def read(self, org: str) -> Mapping[str, M]:
        """Every one of the org's objects of this type, by address; a `ReadError` if any page
        of it can't be read."""
        ...


class Writer[Op](Protocol):
    def run(self, org: str, operation: Op) -> None:
        """Make one change on GitHub; a `WriteRefused` says why GitHub wouldn't. A writer doesn't
        check an operation's `expect`: apply re-reads and compares before it runs one."""
        ...
