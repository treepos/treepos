"""A toy GitHub object type: what a test declares for the objects it plans, with the hooks it
isn't about left inert, so it says only the parts it is: how its objects are addressed, diffed
and, where it matters, ordered, removed or described."""

from collections.abc import Callable, Mapping, Sequence
from typing import Any, TypedDict, Unpack

from treepos.core.paths import NodePath
from treepos.framework.described import Described
from treepos.framework.notice import Notice
from treepos.framework.object_type import Key, ObjectType, Renames, Seen
from treepos.framework.run import Run

RUN = Run("1", NodePath(("acme",)))  # a run planning org acme, which a toy type's hooks never read


class Hooks[M, Op](TypedDict, total=False):
    """The parts of an `ObjectType` beyond the three every toy gives."""

    remove: Callable[[Sequence[M], Run], tuple[Op, ...]]
    describe: Callable[[Op, str], Described]
    read_back: Callable[[Described, str], Op]
    unmet: Callable[[Op, Mapping[str, M]], str | None]
    needs: Callable[[Op], tuple[Key, ...]]
    provides: Callable[[Op], tuple[Key, ...]]
    follow: Callable[[M, Renames], M]
    within: Callable[[M], tuple[Key, ...]]
    as_parent: Callable[[M], M]
    managed: Callable[[M, Run], bool]
    notice: Callable[[M, M | None, Sequence[M], Run], tuple[Notice, ...]]
    limits: Callable[[M, Seen], tuple[Notice, ...]]
    alongside: Callable[[Op, int, Seen], tuple[tuple[str, object], ...]]


def _remove_nothing(lives: Sequence[Any], run: Run) -> tuple[Any, ...]:
    return ()


def _describe(operation: Any, org: str) -> Described:
    return Described("toy", {}, {}, {})


def _read_back(described: Described, org: str) -> Any:
    return None


def _met(operation: Any, live: Mapping[str, Any]) -> str | None:
    return None


def toy_type[M, Op](
    name: str,
    address: Callable[[M], str],
    diff: Callable[[M, M | None], tuple[Op, ...]],
    **hooks: Unpack[Hooks[M, Op]],
) -> ObjectType[M, Op]:
    """An object type of `name`, its objects told apart by `address` and its operations between
    desired and live given by `diff`.

    `hooks` are any other part of an `ObjectType`, such as `remove`, `needs` or `follow`. Left
    out, nothing is removed, an operation describes as an empty `toy`, reads back as nothing and
    has no unmet precondition.
    """
    inert: dict[str, Any] = {
        "remove": _remove_nothing,
        "describe": _describe,
        "read_back": _read_back,
        "unmet": _met,
    }
    given: dict[str, Any] = {**inert, **hooks}
    return ObjectType(name=name, address=address, diff=diff, **given)
