"""The org's diff and removal: nothing to change, as no org setting is managed, and nothing to
remove, as treepos never removes an org."""

from collections.abc import Sequence

from treepos.github.organization.model import Org


def diff(desired: Org, live: Org | None) -> tuple[()]:
    return ()


def remove(live: Sequence[Org]) -> tuple[()]:
    return ()
