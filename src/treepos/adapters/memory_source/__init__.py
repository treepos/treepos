"""A source held in memory: files by repo, revision and path, for tests and previews. A path
that's a folder of the files it holds isn't a file."""

from collections.abc import Mapping

from treepos.core.files import FileAt, Revision
from treepos.ports.source import NoRepo, NotAFile, SourceError


class MemorySource:
    def __init__(self, repos: Mapping[str, Mapping[Revision, Mapping[str, str]]]) -> None:
        self._repos = repos

    def read(self, at: FileAt) -> str:
        if at.repo not in self._repos:
            raise NoRepo(f"there's no repo {at.repo}", repo=at.repo)
        revisions = self._repos[at.repo]
        if at.revision not in revisions:
            raise SourceError(f"{at.repo} has no {at.revision}")
        files = revisions[at.revision]
        if at.path in files:
            return files[at.path]
        if any(path.startswith(f"{at.path}/") for path in files):
            raise NotAFile(f"{at} is a folder, not a file")
        raise SourceError(f"{at} doesn't exist")
