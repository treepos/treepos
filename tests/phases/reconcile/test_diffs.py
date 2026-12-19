"""Each planned object's operations against its live one, but for what the org doesn't offer."""

from dataclasses import dataclass, replace
from typing import Any

from tests.support.toy_type import toy_type

from treepos.core.codes import Code
from treepos.core.paths import NodePath
from treepos.framework.notice import Notice
from treepos.framework.object_type import Key, ObjectType, Seen
from treepos.framework.tree import Wanted
from treepos.phases.reconcile.diffs import operations, refused

ACME = NodePath(("acme",))


@dataclass(frozen=True)
class Dir:
    """A toy object: a directory, under a parent by name, which may ask for a wiki no org offers."""

    name: str
    parent: str | None = None
    size: int = 0
    wiki: bool = False
    as_parent: bool = False


@dataclass(frozen=True)
class Make:
    dir: Dir


@dataclass(frozen=True)
class Resize:
    name: str
    size: int


def diff(desired: Dir, live: Dir | None) -> tuple[Any, ...]:
    if live is None:
        return (Make(desired),)
    return () if desired.size == live.size else (Resize(desired.name, desired.size),)


def needs(op: Any) -> tuple[Key, ...]:
    return (("dir", op.dir.parent),) if isinstance(op, Make) and op.dir.parent else ()


def provides(op: Any) -> tuple[Key, ...]:
    return (("dir", op.dir.name),) if isinstance(op, Make) else ()


def limits(d: Dir, live: Seen) -> tuple[Notice, ...]:
    return (Notice(Code.PLAN_LIMITATION, {"problem": "no wikis"}),) if d.wiki else ()


DIRS: ObjectType[Dir, Any] = toy_type(
    "dir",
    lambda d: d.name,
    diff,
    needs=needs,
    provides=provides,
    within=lambda d: (("dir", d.parent),) if d.parent else (),
    as_parent=lambda d: replace(d, as_parent=True),
    limits=limits,
)


def want(name: str, **fields: Any) -> Wanted[Dir]:
    return Wanted(DIRS, Dir(name, **fields), ACME)


def plan(wanted: list[Wanted[Dir]], *live: Dir) -> tuple[list[tuple[Any, ...]], list[str]]:
    read = {"dir": {d.name: d for d in live}}
    paired = [w.model.name if w.model.name in read["dir"] else None for w in wanted]
    ops, waiting = operations(wanted, paired, read, read)
    assert all(f.code is Code.PLAN_LIMITATION and f.node == ACME for f in waiting)
    return ops, [f.params["name"] for f in waiting]


def test_what_differs_from_its_live_one_is_changed_and_what_has_none_is_made() -> None:
    ops, waiting = plan([want("a", size=2), want("b")], Dir("a", size=1))
    assert (ops, waiting) == ([(Resize("a", 2),), (Make(Dir("b")),)], [])


def test_one_another_is_within_planned_or_live_is_diffed_as_a_parent() -> None:
    ops, _ = plan([want("a"), want("b", parent="a"), want("c")], Dir("d", parent="c"))
    assert [op.dir.as_parent for (op,) in ops] == [True, False, True]


def test_what_asks_for_what_the_org_doesnt_offer_is_refused() -> None:
    assert refused(want("a", wiki=True), {"dir": {}})
    assert not refused(want("a"), {"dir": {}})


def test_what_needs_a_refused_ones_operations_is_left_out_too_in_turn_each_an_error() -> None:
    ops, waiting = plan([want("a", wiki=True), want("b", parent="a"), want("c", parent="b")])
    assert (ops, waiting) == ([(), (), ()], ["b", "c"])


def test_what_is_left_out_says_what_it_needs_that_isnt_planned() -> None:
    wanted = [want("a", wiki=True), want("b", parent="a")]
    _, waiting = operations(wanted, [None, None], {"dir": {}}, {"dir": {}})
    assert [f.params["problem"] for f in waiting] == ["it needs dir a, which isn't planned"]
