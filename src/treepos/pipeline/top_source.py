"""Where a run reads the tree's files from: the top file's folder from disk, the checkout the
runner runs in, and every other repo from GitHub, once the run has signed in to it, each named
`owner/name`. A run that reads a live-state file signs in to nothing, so a ref into another repo is
left unresolved, saying why.

Which org the tree is in is the top org's, whose login the walk tells `TopOrg` as soon as it has
validated the top file's object, before it reads any ref: a repo named on its own is named in
full in it, and a repo GitHub doesn't have may be one the tree makes, if it's in it.
"""

from typing import Any

from treepos.adapters.local_source import LocalSource
from treepos.core.files import FileAt
from treepos.framework.placed import Placed
from treepos.github.values.full_name import full_name, owner_and_name
from treepos.github.values.login import same_login
from treepos.kinds.organization.login import placed_login
from treepos.pipeline.top_file import TopFile
from treepos.ports.source import Source, SourceError


class TopOrg:
    """The tree's org, once the walk has told it the top file's object: none until then, or if
    that isn't an org."""

    def __init__(self) -> None:
        self.login: str | None = None

    def told(self, top: Placed[Any]) -> None:
        """Told the top file's object, validated, before any ref in it is read."""
        self.login = placed_login(top)

    def in_full(self, name: str) -> str:
        """The repo `name`, named on its own, in full: it's in the tree's org, if it has one."""
        return name if self.login is None else full_name(self.login, name)

    def may_make(self, repo: str) -> bool:
        """Whether the tree may make `repo`, named `owner/name`: whether it's in the tree's org."""
        owner, _ = owner_and_name(repo)
        if self.login is None or owner is None or owner == "":
            return False
        return same_login(owner, self.login)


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
