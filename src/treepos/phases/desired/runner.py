"""The desired phase: every object's desired part, run over the built tree in tree order."""

from collections.abc import Iterator
from typing import Any

from treepos.framework.built import Built
from treepos.framework.run import Run
from treepos.framework.tree import DesiredContext, Wanted


def desired(tree: Built, run: Run) -> tuple[Wanted[Any], ...]:
    """What every object in `tree` wants of GitHub in `run`, each with the node it's declared in."""
    return tuple(_wanted(tree, DesiredContext(tree=tree, run=run)))


def _wanted(built: Built, ctx: DesiredContext) -> Iterator[Wanted[Any]]:
    part = built.placed.definition.kind.desired
    if part is not None:
        yield from part(built, ctx)
    for child in built.children:
        yield from _wanted(child.built, ctx)
