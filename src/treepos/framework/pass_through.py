"""A pass-through: an object that stands in place of its child, wherever an object of a kind goes.

Its spec holds the child at `child`, written in place or brought in by a ref. The child is held as
the position it stands in takes, as if written there, and keeps that position in the tree; the
pass-throughs standing in its place come with it, outermost first, each in the node whose content
holds it. A policy is one.
"""

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from treepos.framework.placed import Placed

if TYPE_CHECKING:  # the built tree holds pass-throughs, so it's named here only for types
    from treepos.framework.built import Built

CHILD = "child"  # the field of a pass-through's spec that holds what it passes through


def child_of(pass_through: Placed[Any]) -> object:
    """What `pass_through` passes through, as written."""
    return getattr(pass_through.spec, CHILD)


type Above = tuple[tuple[Built, int], ...]
"""The pass-throughs above a place in the tree, outermost first, each with its child's node depth:
how many handles the node its child is in has, its child being what every pass-through inside it
passes through too."""


@dataclass(frozen=True)
class Wrapping:
    """A pass-through above an object: it, and how many nodes the object is below its child.

    Never below 0: what's written in the pass-through's own file, in its child's place, such as
    the ref that brings the child in, is the child's.
    """

    wrapper: Built
    depth: int


def wrappings(above: Above, kind: object, nodes: int) -> tuple[Wrapping, ...]:
    """The pass-throughs in `above` of `kind`, each with the depth of an object in a node of
    `nodes` handles below its child."""
    return tuple(
        Wrapping(wrapper, max(0, nodes - base))
        for wrapper, base in above
        if wrapper.placed.definition.kind is kind
    )
