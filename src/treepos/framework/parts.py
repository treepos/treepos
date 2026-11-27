"""A kind's parts: the logic it gives each phase, as typed functions.

A part left as None is a phase the kind takes no part in. Adding a phase's part is one field here.
"""

from collections.abc import Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING

from treepos.core.files import FileAt

if TYPE_CHECKING:  # the built tree names the kinds, so it's named here only for types
    from collections.abc import Iterable
    from typing import Any

    from treepos.framework.built import Built
    from treepos.framework.problem import Problem
    from treepos.framework.tree import TreeContext, Wanted

type Locate = Callable[[Built, FileAt], FileAt]
"""A ref's part: the file it points at, given the ref as built and the file it's written in.

A ref that points nowhere it may, such as `..` out of its repo, raises `LocateError`.
"""


class LocateError(ValueError):
    """Why a ref points nowhere: reported as the ref's finding."""


type Desire = Callable[[Built, TreeContext], Iterable[Wanted[Any]]]
"""A kind's part in planning: the GitHub objects one of its objects wants, given the tree."""


type TreeCheck = Callable[[Built, TreeContext], Iterable[Problem]]
"""A kind's rules on one of its objects that need the whole tree, run once it's built."""


@dataclass(frozen=True, kw_only=True)
class Parts:
    locate: Locate | None = None
    tree_check: TreeCheck | None = None
    desired: Desire | None = None
