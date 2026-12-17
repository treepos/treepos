"""What a pass-through's `bounds` part is given, an object as its file writes it, and what it gives
back: the object as it ends up, which the pass-through may have filled where the file writes
nothing, and what's wrong with it."""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from treepos.core.outcome import Outcome
from treepos.framework.built import Built
from treepos.framework.holds import Held
from treepos.framework.placed import Placed
from treepos.framework.problem import Problem


@dataclass(frozen=True)
class Holding:
    """What holds an object: the holder, the path of the field it's held in, in the holder's spec,
    and the pass-throughs above the holder."""

    placed: Placed[Any]
    field: tuple[str, ...]
    above: tuple[Built, ...]


@dataclass(frozen=True)
class Written:
    placed: Placed[Any]  # the object, validated as its file writes it
    spec: Held  # its spec as the file writes it, with no key for what it leaves out
    revalidate: Callable[[Held], Outcome[Placed[Any] | None]]  # the object with another spec
    # What holds it, outermost first: its holder, then that holder's holder while each is an entry.
    holders: tuple[Holding, ...] = ()


@dataclass(frozen=True)
class Bounded:
    placed: Placed[Any]  # the object as it ends up
    problems: tuple[Problem, ...] = ()
