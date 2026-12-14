"""Where a run reads the tree's files from: the top file's folder from disk, the checkout the
runner runs in, and every other repo from GitHub, once the run has signed in to it, each named
`owner/name`. A run that reads a live-state file signs in to nothing, so a ref into another repo is
left unresolved, saying why.
"""

from treepos.adapters.local_source import LocalSource
from treepos.core.files import FileAt
from treepos.pipeline.tree.top_file import TopFile
from treepos.ports.source import Source, SourceError


class TopSource:
    def __init__(self, top: TopFile, github: Source | None = None) -> None:
        self._own = (top.file.repo, top.file.revision)
        self._local = LocalSource({self._own: top.folder})
        self._github = github  # which names each repo `owner/name`, once the run has signed in

    def read(self, at: FileAt) -> str:
        if (at.repo, at.revision) == self._own:
            return self._local.read(at)
        if self._github is None:
            raise SourceError(
                f"{at} is in another repo, read from GitHub, which a run against a live-state"
                " file doesn't sign in to"
            )
        return self._github.read(at)
