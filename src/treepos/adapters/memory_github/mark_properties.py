"""The in-memory GitHub's mark properties, with GitHub's rules for them.

The rules are the mark properties contract's (tests/contracts/mark_properties.py): the org defines
all of treepos's mark properties or none, and one defined without the others is a read failure,
never none; defining them defines every one, whichever are defined already, as GitHub's call
creates or updates.
"""

from collections.abc import Mapping

from treepos.adapters.memory_github.store import MemoryGitHub
from treepos.github.mark_properties.as_read import ChangedByHand, as_read
from treepos.github.mark_properties.definitions import DEFINITIONS
from treepos.github.mark_properties.model import MarkProperties
from treepos.github.mark_properties.operations import MarkPropertiesOperation
from treepos.github.repository.marks import PROPERTIES
from treepos.ports.github import ReadError, WriteRefused


class MarkPropertiesReader:
    def __init__(self, github: MemoryGitHub) -> None:
        self._github = github

    def read(self, org: str) -> Mapping[str, MarkProperties]:
        defined = self._github.properties(org)  # by name: each is taken to be as treepos defines it
        try:
            return as_read(d for d in DEFINITIONS if d.name in defined)
        except ChangedByHand as error:
            raise ReadError(f"{org}'s {error}") from error


class MarkPropertiesWriter:
    def __init__(self, github: MemoryGitHub) -> None:
        self._github = github

    def run(self, org: str, operation: MarkPropertiesOperation) -> None:
        try:
            defined = self._github.properties(org)
        except ReadError as error:
            raise WriteRefused(str(error)) from error
        defined.update(PROPERTIES)
