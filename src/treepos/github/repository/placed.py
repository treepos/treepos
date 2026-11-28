"""An org's repos placed for the tree that reads them, by address.

Two the tree marks managed under one node and handle can't both be that object's repo: they're
`Unplaceable`, which a reader reports as a read failure, never as one of them or none (I6).
"""

from collections.abc import Iterable
from dataclasses import replace

from treepos.github.repository.address import address
from treepos.github.repository.model import Placing, Repo


class Unplaceable(ValueError):
    """Repos a reader can't give by address."""


def placed(repos: Iterable[Repo], placing: Placing) -> dict[str, Repo]:
    found: dict[str, Repo] = {}
    for repo in repos:
        seen = replace(repo, placing=placing)
        if (at := address(seen)) in found:
            raise Unplaceable(f"repos {found[at].name} and {repo.name} are both marked {at}")
        found[at] = seen
    return found
