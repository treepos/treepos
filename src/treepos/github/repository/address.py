"""Where a repo is in its org: its name, as GitHub compares names.

So an org's live repos, given by address, are each under its name, whatever its marks say; which of
them is already a declared one's is `own.py`'s.
"""

from collections.abc import Iterable
from dataclasses import replace

from treepos.github.repository.model import Repo


def address(repo: Repo) -> str:
    return at(repo.name)


def at(name: str) -> str:
    """The address of the repo `name`."""
    return name.lower()


def by_address(repos: Iterable[Repo], tree: str) -> dict[str, Repo]:
    """An org's live repos as the tree whose ID is `tree` reads them, by address."""
    return {address(repo): replace(repo, read_by=tree) for repo in repos}
