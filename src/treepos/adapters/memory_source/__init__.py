"""A source held in memory: files by repo, revision and path, for tests and previews."""

from collections.abc import Mapping

from treepos.core.files import FileAt, Revision
from treepos.ports.source import SourceError


class MemorySource:
    def __init__(self, repos: Mapping[str, Mapping[Revision, Mapping[str, str]]]) -> None:
        self._repos = repos

    def read(self, at: FileAt) -> str:
        if at.repo not in self._repos:
            raise SourceError(f"there's no repo {at.repo}")
        revisions = self._repos[at.repo]
        if at.revision not in revisions:
            raise SourceError(f"{at.repo} has no {at.revision}")
        files = revisions[at.revision]
        if at.path not in files:
            raise SourceError(f"{at} doesn't exist")
        return files[at.path]
