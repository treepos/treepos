"""The source held in memory, against the source contract."""

from collections.abc import Mapping

from tests.contracts.source import SourceContract

from treepos.adapters.memory_source import MemorySource
from treepos.core.files import FileAt, Revision
from treepos.ports.source import Source


class TestMemorySource(SourceContract):
    def make(self, files: Mapping[FileAt, str]) -> Source:
        repos: dict[str, dict[Revision, dict[str, str]]] = {}
        for at, text in files.items():
            repos.setdefault(at.repo, {}).setdefault(at.revision, {})[at.path] = text
        return MemorySource(repos)
