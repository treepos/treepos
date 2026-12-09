"""The repos reader for a tree: an adapter's, which knows no tree, told to read in full each repo
the tree manages, and each repo it reads given the tree's ID (`Repo.read_by`), so the tree's own
marks are told from another tree's."""

from collections.abc import Callable, Mapping
from dataclasses import replace

from treepos.github.repository.model import Repo, managed_by
from treepos.ports.github import Reader

type Full = Callable[[Repo], bool]  # whether a repo is read in full


def tree_repos(make: Callable[[Full], Reader[Repo]], tree: str) -> Reader[Repo]:
    """The repos reader `make` builds, for the tree whose ID is `tree`."""
    return _TreeRepos(make(lambda repo: managed_by(repo, tree)), tree)


class _TreeRepos:
    def __init__(self, reader: Reader[Repo], tree: str) -> None:
        self._reader, self._tree = reader, tree

    def read(self, org: str) -> Mapping[str, Repo]:
        return {
            at: replace(repo, read_by=self._tree) for at, repo in self._reader.read(org).items()
        }
