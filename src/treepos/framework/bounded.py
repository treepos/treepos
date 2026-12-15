"""What a pass-through's `bounds` part is given, an object as its file writes it, and what it gives
back: the object as it ends up, which the pass-through may have filled where the file writes
nothing, and what's wrong with it."""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from treepos.core.outcome import Outcome
from treepos.framework.holds import Held
from treepos.framework.placed import Placed
from treepos.framework.problem import Problem


@dataclass(frozen=True)
class Written:
    placed: Placed[Any]  # the object, validated as its file writes it
    spec: Held  # its spec as the file writes it, with no key for what it leaves out
    revalidate: Callable[[Held], Outcome[Placed[Any] | None]]  # the object with another spec


@dataclass(frozen=True)
class Bounded:
    placed: Placed[Any]  # the object as it ends up
    problems: tuple[Problem, ...] = ()
