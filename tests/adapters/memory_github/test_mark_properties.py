"""The in-memory GitHub's mark properties, against the mark properties contract."""

from tests.contracts.mark_properties import ORG, MarkPropertiesContract

from treepos.adapters.memory_github.mark_properties import (
    MarkPropertiesReader,
    MarkPropertiesWriter,
)
from treepos.adapters.memory_github.store import MemoryGitHub
from treepos.github.mark_properties.model import MarkProperties
from treepos.github.mark_properties.operations import MarkPropertiesOperation
from treepos.ports.github import Reader, Writer


class TestMemoryMarkProperties(MarkPropertiesContract):
    def make(
        self, defined: frozenset[str]
    ) -> tuple[Reader[MarkProperties], Writer[MarkPropertiesOperation]]:
        github = MemoryGitHub(orgs=[ORG])
        github.properties(ORG).update(defined)
        return MarkPropertiesReader(github), MarkPropertiesWriter(github)
