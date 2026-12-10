"""The desired phase: every object's desired part, run over the built tree in tree order. What each
says it wants is collected with the node it's declared in, beside what's barred and each type only
one node can want, with that node."""

from collections.abc import Iterator, Mapping
from dataclasses import dataclass, field
from typing import Any

from treepos.core.paths import NodePath
from treepos.framework.built import Built
from treepos.framework.object_type import Key
from treepos.framework.run import Run
from treepos.framework.tree import Barred, DesiredContext, OnlyHere, Wanted


@dataclass(frozen=True)
class Desired:
    wanted: tuple[Wanted[Any], ...]
    barred: frozenset[Key] = frozenset()  # removed first, whatever is held
    alone: Mapping[str, NodePath] = field(default_factory=dict[str, NodePath])  # type: its node


def desired(tree: Built, run: Run) -> Desired:
    """What every object in `tree` wants of GitHub in `run`, what's barred, and what's wanted alone.
    Two nodes wanting one type alone is a bug in their kinds."""
    wanted: list[Wanted[Any]] = []
    barred: set[Key] = set()
    alone: dict[str, NodePath] = {}
    for node, said in _said(tree, DesiredContext(tree=tree, run=run)):
        if isinstance(said, Barred):
            barred.add(said.key)
        elif isinstance(said, OnlyHere):
            name = said.type.name
            if alone.setdefault(name, node) != node:
                raise ValueError(f"{name}s are wanted alone at both {alone[name]} and {node}")
        else:
            wanted.append(said)
    return Desired(tuple(wanted), frozenset(barred), alone)


def _said(
    built: Built, ctx: DesiredContext
) -> Iterator[tuple[NodePath, Wanted[Any] | Barred | OnlyHere]]:
    part = built.placed.definition.kind.desired
    if part is not None:
        yield from ((built.node, said) for said in part(built, ctx))
    for child in built.children:
        yield from _said(child.built, ctx)
