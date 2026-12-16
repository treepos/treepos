"""The in-memory GitHub's custom property definitions, with GitHub's rules for them.

The rules are the mark properties contract's (tests/contracts/mark_properties.py): an org lists
the definitions it holds, each as defined; defining some creates or updates each of them, as
GitHub's call does, and no other. A definition that's required with no default value is
refused, as GitHub refuses it, and none is defined.
"""

from collections.abc import Mapping

from treepos.adapters.memory_github.store import MemoryGitHub
from treepos.github.mark_properties.model import ADDRESS, MarkProperties
from treepos.github.mark_properties.operations import MarkPropertiesOperation
from treepos.ports.github import ReadError, WriteRefused


class MarkPropertiesReader:
    def __init__(self, github: MemoryGitHub) -> None:
        self._github = github

    def read(self, org: str) -> Mapping[str, MarkProperties]:
        return {ADDRESS: MarkProperties(tuple(self._github.properties(org).values()))}


class MarkPropertiesWriter:
    def __init__(self, github: MemoryGitHub) -> None:
        self._github = github

    def run(self, org: str, operation: MarkPropertiesOperation) -> None:
        try:
            defined = self._github.properties(org)
        except ReadError as error:
            raise WriteRefused(str(error)) from error
        if lacking := [
            d.name for d in operation.definitions if d.required and d.default_value is None
        ]:
            raise WriteRefused(f"required with no default value: {', '.join(lacking)}")
        defined.update({d.name: d for d in operation.definitions})
