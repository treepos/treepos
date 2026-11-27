"""A GitHub object type, as the phases see it: how one is addressed, diffed and removed.

Each type fills it in with its own model and operations, `ObjectType[Team, TeamOperation]`, so the
reconciler handles every type the same way without naming any.
"""

from collections.abc import Callable
from dataclasses import dataclass


@dataclass(frozen=True, kw_only=True)
class ObjectType[M, Op]:
    name: str
    address: Callable[[M], str]  # what GitHub tells two of the type apart by, such as a slug
    diff: Callable[[M, M | None], tuple[Op, ...]]  # desired and live: the operations between them
    remove: Callable[[M], Op]  # a live one nobody declares
