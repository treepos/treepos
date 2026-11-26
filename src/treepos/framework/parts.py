"""A kind's parts: the logic it gives each phase, as typed functions.

A part left as None is a phase the kind takes no part in. Adding a phase's part is one field here.
"""

from collections.abc import Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING

from treepos.core.files import FileAt

if TYPE_CHECKING:  # the built tree names the kinds, so it's named here only for types
    from treepos.framework.built import Built

type Locate = Callable[[Built, FileAt], FileAt]
"""A ref's part: the file it points at, given the ref as built and the file it's written in.

A ref that points nowhere it may, such as `..` out of its repo, raises `LocateError`.
"""


class LocateError(ValueError):
    """Why a ref points nowhere: reported as the ref's finding."""


@dataclass(frozen=True, kw_only=True)
class Parts:
    locate: Locate | None = None
