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
    from treepos.framework.bounded import Bounded, Written
    from treepos.framework.built import Built
    from treepos.framework.pass_through import Wrapping
    from treepos.framework.problem import Problem
    from treepos.framework.tree import Barred, DesiredContext, OnlyHere, TreeContext, Wanted


@dataclass(frozen=True)
class Located:
    """Where a ref points: its file, and the renderer kind it names to read it, if any."""

    file: FileAt
    renderer: str | None


type Locate = Callable[[Built, FileAt], Located]
"""A ref's part: where it points, given the ref as built and the file it's written in.

A ref that points nowhere it may, such as `..` out of its repo, raises `LocateError`.
"""


class LocateError(ValueError):
    """Why a ref points nowhere: reported as the ref's finding."""


type Desire = Callable[[Built, DesiredContext], Iterable[Wanted[Any] | Barred | OnlyHere]]
"""A kind's part in planning: the GitHub objects one of its objects wants, given the tree and the
run, and what it bars and wants alone (`framework/tree.py`)."""


type TreeCheck = Callable[[Built, TreeContext], Iterable[Problem]]
"""A kind's rules on one of its objects that need the whole tree, run once it's built."""


type Bounds = Callable[[Sequence[Wrapping], Written], Bounded]
"""A pass-through's part: given every pass-through above an object of the part's kind, outermost
first, and the object, a ref among them, as its file writes it, the object as it ends up, filled
where its file writes nothing, and what's wrong with it."""


type SubtreeBounds = Callable[[Built, Built, frozenset[NodePath]], Iterable[tuple[Built, Problem]]]
"""A pass-through's part on its own subtree: given it, the child it stands around, and the nodes
held already, what's wrong across what it passes through; each problem with the object it's
about."""


@dataclass(frozen=True, kw_only=True)
class Parts:
    locate: Locate | None = None
    tree_check: TreeCheck | None = None
    desired: Desire | None = None
    bounds: Bounds | None = None
    subtree_bounds: SubtreeBounds | None = None
