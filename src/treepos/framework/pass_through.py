"""A pass-through: an object that stands in place of its child, wherever an object of a kind goes.

Its spec holds the child at `child`, written in place or brought in by a ref. The child is held as
the position it stands in takes, as if written there, and keeps that position in the tree; the
pass-throughs standing in its place come with it, outermost first, each in the node whose content
holds it. A policy is one.
"""

from typing import Any

from treepos.framework.placed import Placed

CHILD = "child"  # the field of a pass-through's spec that holds what it passes through


def child_of(pass_through: Placed[Any]) -> object:
    """What `pass_through` passes through, as written."""
    return getattr(pass_through.spec, CHILD)
