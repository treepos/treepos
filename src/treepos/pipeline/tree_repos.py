"""The repos reader for a tree: an adapter's, which knows no tree, told to read in full each repo
the tree manages."""

from collections.abc import Callable

from treepos.framework.run import Run
from treepos.github.repository.model import Repo, managed
from treepos.ports.github import Reader

type Full = Callable[[Repo], bool]  # whether a repo is read in full


def tree_repos(make: Callable[[Full], Reader[Repo]], tree: str) -> Reader[Repo]:
    """The repos reader `make` builds, for the tree whose ID is `tree`."""
    run = Run(tree)
    return make(lambda repo: managed(repo, run))
