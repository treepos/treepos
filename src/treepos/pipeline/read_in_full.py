"""Which repos a tree reads in full: those it manages. The adapter's repos reader knows no tree, so
is told."""

from collections.abc import Callable

from treepos.framework.run import Run
from treepos.github.repository.model import Repo, managed


def read_in_full(run: Run) -> Callable[[Repo], bool]:
    """Whether the tree `run` plans reads a repo in full."""
    return lambda repo: managed(repo, run)
