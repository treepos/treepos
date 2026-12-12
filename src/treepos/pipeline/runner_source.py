"""Where a run reads the tree's files from: the runner file's folder from disk, the checkout the
runner runs in, and every other repo from GitHub, once the run has signed in to it, each named
`owner/name`. A run that reads a live-state file signs in to nothing, so a ref into another repo is
left unresolved, saying why."""

from dataclasses import dataclass

from treepos.adapters.local_source import LocalSource
from treepos.core.files import FileAt
from treepos.github.values.full_name import full_name, owner_and_name
from treepos.github.values.login import same_login
from treepos.pipeline.runner_folder import RunnerFolder
from treepos.ports.source import Source, SourceError


@dataclass(frozen=True)
class OtherRepos:
    """Where every repo but the runner's is read, once the run has signed in."""

    source: Source  # which names each repo `owner/name`
    org: str  # the login of the tree's org

    def in_full(self, name: str) -> str:
        """The repo `name`, named on its own, in full: it's in the tree's org."""
        return full_name(self.org, name)

    def may_make(self, repo: str) -> bool:
        """Whether the tree may make `repo`, named `owner/name`: whether it's in the tree's org."""
        owner, _ = owner_and_name(repo)
        return owner is not None and owner != "" and same_login(owner, self.org)


class RunnerSource:
    def __init__(self, folder: RunnerFolder, github: OtherRepos | None = None) -> None:
        self._own = (folder.file.repo, folder.file.revision)
        self._local = LocalSource({self._own: folder.path})
        self._github = github

    def read(self, at: FileAt) -> str:
        if (at.repo, at.revision) == self._own:
            return self._local.read(at)
        if self._github is None:
            raise SourceError(
                f"{at} is in another repo, read from GitHub, which a run against a live-state"
                " file doesn't sign in to"
            )
        return self._github.source.read(at)
