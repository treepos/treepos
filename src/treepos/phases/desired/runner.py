"""The desired phase: every object's desired part, run over the built tree in tree order."""

from collections.abc import Iterator
from typing import Any

from treepos.framework.built import Built
from treepos.framework.tree import TreeContext, Wanted


def desired(tree: Built) -> tuple[Wanted[Any], ...]:
    """What every object in `tree` wants of GitHub, each with the node it's declared in."""
    ctx = TreeContext(tree=tree)
    return tuple(_wanted(tree, ctx))


def _wanted(built: Built, ctx: TreeContext) -> Iterator[Wanted[Any]]:
    part = built.placed.definition.kind.desired
    if part is not None:
        yield from part(built, ctx)
    for child in built.children:
        yield from _wanted(child.built, ctx)
