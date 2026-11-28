"""The in-memory GitHub's mark properties, with GitHub's rules for them.

The rules are the mark properties contract's (tests/contracts/mark_properties.py): the org defines
all of treepos's mark properties or none, and one defined without the others is a read failure,
never none; defining them where some are defined is refused.
"""

from collections.abc import Mapping

from treepos.adapters.memory_github.store import MemoryGitHub
from treepos.github.mark_properties.model import ADDRESS, MarkProperties
from treepos.github.mark_properties.operations import MarkPropertiesOperation
from treepos.github.repository.marks import PROPERTIES
from treepos.ports.github import ReadError, WriteRefused


class MarkPropertiesReader:
    def __init__(self, github: MemoryGitHub) -> None:
        self._github = github

    def read(self, org: str) -> Mapping[str, MarkProperties]:
        defined = self._github.properties(org) & set(PROPERTIES)
        if not defined:
            return {}
        if missing := sorted(set(PROPERTIES) - defined):
            raise ReadError(f"the org doesn't define the mark properties {', '.join(missing)}")
        return {ADDRESS: MarkProperties()}


class MarkPropertiesWriter:
    def __init__(self, github: MemoryGitHub) -> None:
        self._github = github

    def run(self, org: str, operation: MarkPropertiesOperation) -> None:
        try:
            defined = self._github.properties(org)
        except ReadError as error:
            raise WriteRefused(str(error)) from error
        if defined & set(PROPERTIES):
            raise WriteRefused("the org defines treepos's mark properties already")
        defined.update(PROPERTIES)
