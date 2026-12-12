"""A kind's parts: the logic it gives each phase, as typed functions.

A part left as None is a phase the kind takes no part in. Adding a phase's part is one field here.
"""

from collections.abc import Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING

from treepos.core.files import FileAt

if TYPE_CHECKING:  # the built tree names the kinds, so it's named here only for types
    from collections.abc import Iterable, Sequence
    from typing import Any

    from treepos.core.paths import NodePath
    from treepos.framework.built import Built
    from treepos.framework.pass_through import Wrapping
    from treepos.framework.problem import Problem
    from treepos.framework.tree import Barred, DesiredContext, OnlyHere, TreeContext, Wanted


@dataclass(frozen=True)
class Located:
    """Where a ref points: its file, and the renderer kind it names to read it, if any."""

    file: FileAt
    renderer: str | None


type InFull = Callable[[str], str]
"""How a repo named on its own is named in full, once the runner has said where such repos are."""

type Locate = Callable[[Built, FileAt, InFull | None], Located]
"""A ref's part: where it points, given the ref as built, the file it's written in, and how a repo
named on its own is named in full, once that's known.

A ref that points nowhere it may, such as `..` out of its repo, raises `LocateError`.
"""


class LocateError(ValueError):
    """Why a ref points nowhere: reported as the ref's finding."""


type Desire = Callable[[Built, DesiredContext], Iterable[Wanted[Any] | Barred | OnlyHere]]
"""A kind's part in planning: the GitHub objects one of its objects wants, given the tree and the
run, and what it bars and wants alone (`framework/tree.py`)."""


type TreeCheck = Callable[[Built, TreeContext], Iterable[Problem]]
"""A kind's rules on one of its objects that need the whole tree, run once it's built."""


type Bounds = Callable[[Sequence[Wrapping], Built], Iterable[tuple[Built, Problem]]]
"""A pass-through's part: what's wrong with an object, given every pass-through above it of the
part's kind, outermost first, and the object; each problem with the object it's about, which may
be a pass-through in the chain."""


type Admits = Callable[[Sequence[Wrapping], Built], Iterable[Problem]]
"""A pass-through's part on a ref below it, before it's fetched: what's wrong with the ref, as
built, given every pass-through of its kind above it, outermost first."""


type SubtreeBounds = Callable[
    [Built, Built, Sequence[Wrapping], frozenset[NodePath]], Iterable[tuple[Built, Problem]]
]
"""A pass-through's part on its own subtree: given it, the child it stands around, the
pass-throughs of its kind above it, outermost first, and the nodes held already, what's wrong
across what it passes through; each problem with the object it's about."""


@dataclass(frozen=True, kw_only=True)
class Parts:
    locate: Locate | None = None
    tree_check: TreeCheck | None = None
    desired: Desire | None = None
    bounds: Bounds | None = None
    subtree_bounds: SubtreeBounds | None = None
    admits: Admits | None = None
