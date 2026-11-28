"""Reconcile: what's wanted against what's live, paired by address, as ordered operations."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from typing import Any

import pytest

from treepos.core.codes import Code
from treepos.core.findings import Finding
from treepos.core.live import Unknown
from treepos.core.paths import NodePath
from treepos.framework.described import Described
from treepos.framework.object_type import ObjectType
from treepos.framework.tree import Wanted
from treepos.phases.observe.runner import Snapshot
from treepos.phases.reconcile.plan import Planned
from treepos.phases.reconcile.runner import reconcile

ACME = NodePath(("acme",))
SUB = ACME.child("sub")
OTHER = ACME.child("other")


@dataclass(frozen=True)
class Dir:
    """A toy object: a directory, under a parent directory by name."""

    name: str
    parent: str | None = None
    size: int = 0


@dataclass(frozen=True)
class Make:
    dir: Dir


@dataclass(frozen=True)
class Resize:
    name: str
    size: int


@dataclass(frozen=True)
class Rename:
    old: str
    new: str


@dataclass(frozen=True)
class Drop:
    name: str


def diff(desired: Dir, live: Dir | None) -> tuple[Any, ...]:
    if live is None:
        return (Make(desired),)
    ops: list[Any] = []
    if desired.name != live.name:
        ops.append(Rename(live.name, desired.name))
    if desired.size != live.size:
        ops.append(Resize(desired.name, desired.size))
    return tuple(ops)


def remove(lives: Sequence[Dir]) -> tuple[Any, ...]:
    return tuple(Drop(d.name) for d in lives)


def needs(op: Any) -> tuple[tuple[str, str], ...]:
    return (("dir", op.dir.parent),) if isinstance(op, Make) and op.dir.parent else ()


def provides(op: Any) -> tuple[tuple[str, str], ...]:
    if isinstance(op, Make):
        return (("dir", op.dir.name),)
    return (("dir", op.new),) if isinstance(op, Rename) else ()


def follow(live: Dir, renames: Mapping[str, Mapping[str, str]]) -> Dir:
    dirs = renames.get("dir", {})
    return replace(live, parent=dirs.get(live.parent, live.parent)) if live.parent else live


DIRS = ObjectType[Dir, Any](
    name="dir",
    address=lambda d: d.name,
    diff=diff,
    remove=remove,
    describe=lambda op, org: Described("toy", {}, {}, {}),
    read_back=lambda described, org: None,
    unmet=lambda op, live: None,
    needs=needs,
    provides=provides,
    follow=follow,
    within=lambda d: (("dir", d.parent),) if d.parent else (),
)


def want(name: str, node: NodePath = ACME, **fields: Any) -> Wanted[Dir]:
    former = tuple(fields.pop("former", ()))
    return Wanted(DIRS, Dir(name, **fields), node, former=former)


def plan(
    wanted: list[Wanted[Any]],
    live: dict[str, Dir] | Unknown,
    findings: tuple[Finding, ...] = (),
) -> tuple[list[Any], list[tuple[Code, NodePath]]]:
    outcome = reconcile(
        tuple(wanted), Snapshot("acme", {"dir": live}), {"dir": DIRS}, findings=findings
    )
    ops = [p.operation for p in outcome.value.operations]
    assert all(isinstance(p, Planned) and p.type == "dir" for p in outcome.value.operations)
    return ops, [(f.code, f.node) for f in outcome.findings]


def test_what_github_lacks_is_made_and_what_differs_is_changed() -> None:
    ops, findings = plan([want("a", size=1), want("b", size=2)], {"b": Dir("b", size=1)})
    assert (ops, findings) == ([Make(Dir("a", size=1)), Resize("b", 2)], [])


def test_a_live_object_under_a_former_address_is_renamed_not_made_again() -> None:
    ops, _ = plan([want("new", former=["old"])], {"old": Dir("old")})
    assert ops == [Rename("old", "new")]


def test_a_live_object_nobody_wants_is_removed_after_everything_else() -> None:
    ops, _ = plan([want("a")], {"a": Dir("a", size=5), "gone": Dir("gone")})
    assert ops == [Resize("a", 0), Drop("gone")]


def test_a_removal_waits_for_every_change_so_one_failing_keeps_it_from_removing_anything() -> None:
    wanted = (want("a", size=1), want("b", size=1))
    snapshot = Snapshot("acme", {"dir": {"gone": Dir("gone"), "x": Dir("x")}})
    outcome = reconcile(wanted, snapshot, {"dir": DIRS})
    assert [p.needs for p in outcome.value.operations] == [(), (), (0, 1), (0, 1)]


def test_an_operation_waits_for_what_it_needs() -> None:
    ops, _ = plan([want("child", parent="parent"), want("parent")], {})
    assert ops == [Make(Dir("parent")), Make(Dir("child", parent="parent"))]


def test_two_objects_wanting_one_address_are_both_errors_and_both_held() -> None:
    ops, findings = plan([want("c"), want("a", SUB), want("a", OTHER, size=9)], {})
    assert ops == [Make(Dir("c"))]
    assert findings == [
        (Code.NAME_CLAIMED_TWICE, SUB),
        (Code.NAME_CLAIMED_TWICE, OTHER),
        (Code.NODE_HELD, SUB),
        (Code.NODE_HELD, OTHER),
    ]


def test_a_claim_twice_names_the_other_claimant() -> None:
    outcome = reconcile(
        (want("a", SUB), want("a", OTHER)), Snapshot("acme", {"dir": {}}), {"dir": DIRS}
    )
    assert outcome.findings[0].summary == "dir a is claimed here and by acme/other: one must go"


def test_a_held_node_says_what_held_it_and_a_warning_holds_nothing() -> None:
    found = (Finding(Code.SCHEMA_INVALID, SUB), Finding(Code.NODE_HELD, OTHER))
    outcome = reconcile(
        (want("b", OTHER),), Snapshot("acme", {"dir": {}}), {"dir": DIRS}, findings=found
    )
    [held] = outcome.findings
    assert outcome.value.held == {SUB: (Code.SCHEMA_INVALID,)}
    assert held.summary == (
        "held with everything below it: nothing is planned for them, and nothing is removed, "
        "until this is fixed: schema_invalid"
    )
    assert [p.operation for p in outcome.value.operations] == [Make(Dir("b"))]


def test_a_live_object_still_under_its_own_address_isnt_taken_by_a_rename() -> None:
    ops, _ = plan([want("b", former=["a"]), want("a")], {"a": Dir("a", size=1)})
    assert ops == [Make(Dir("b")), Resize("a", 0)]


def test_nothing_is_planned_for_a_held_node_and_nothing_is_removed_while_any_is_held() -> None:
    held = (Finding(Code.SCHEMA_INVALID, SUB),)
    ops, findings = plan(
        [want("a", size=1), want("b", SUB, size=2)], {"gone": Dir("gone")}, findings=held
    )
    assert ops == [Make(Dir("a", size=1))]
    assert findings == [(Code.NODE_HELD, SUB)]


def test_a_type_github_couldnt_be_read_for_plans_nothing() -> None:
    ops, _ = plan([want("a")], Unknown("502"))
    assert ops == []


def test_a_hold_on_the_org_plans_nothing_at_all() -> None:
    held = (Finding(Code.LIVE_UNREADABLE, ACME, {"type": "repo", "reason": "502"}),)
    ops, findings = plan([want("a", SUB)], {"gone": Dir("gone")}, findings=held)
    assert (ops, findings) == ([], [(Code.NODE_HELD, ACME)])


def test_a_held_objects_live_one_isnt_taken_by_anothers_former_address() -> None:
    held = (Finding(Code.SCHEMA_INVALID, SUB),)
    ops, _ = plan([want("a", SUB), want("b", former=["a"])], {"a": Dir("a")}, findings=held)
    assert ops == [Make(Dir("b"))]


def test_two_objects_naming_one_former_address_are_both_errors() -> None:
    ops, findings = plan(
        [want("b", SUB, former=["a"]), want("c", OTHER, former=["a"])], {"a": Dir("a")}
    )
    assert ops == []
    assert [code for code, _ in findings] == [Code.NAME_CLAIMED_TWICE] * 2 + [Code.NODE_HELD] * 2


def test_one_node_wanting_one_address_twice_is_a_claim_twice_too() -> None:
    ops, findings = plan([want("a"), want("a", size=1)], {})
    assert (ops, findings[-1]) == ([], (Code.NODE_HELD, ACME))


def test_a_live_object_follows_its_parents_rename_so_isnt_moved_again() -> None:
    live = {"p": Dir("p"), "c": Dir("c", parent="p")}
    ops, _ = plan([want("q", former=["p"]), want("c", parent="q")], live)
    assert ops == [Rename("p", "q")]


@dataclass(frozen=True)
class File:
    """A second toy object, kept in a dir, and addressed through it."""

    dir: str
    name: str


@dataclass(frozen=True)
class Put:
    file: File


@dataclass(frozen=True)
class Unlink:
    file: File


FILES = ObjectType[File, Any](
    name="file",
    address=lambda f: f"{f.dir}/{f.name}",
    diff=lambda desired, live: () if live else (Put(desired),),
    remove=lambda lives: tuple(Unlink(f) for f in lives),
    describe=lambda op, org: Described("toy", {}, {}, {}),
    read_back=lambda described, org: None,
    unmet=lambda op, live: None,
    needs=lambda op: (("dir", op.file.dir),) if isinstance(op, Put) else (),
    follow=lambda live, renames: replace(live, dir=renames.get("dir", {}).get(live.dir, live.dir)),
    within=lambda f: (("dir", f.dir),),
)


def both(wanted: list[Wanted[Any]], dirs: dict[str, Dir], files: dict[str, File]) -> list[Any]:
    snapshot = Snapshot("acme", {"dir": dirs, "file": files})
    outcome = reconcile(tuple(wanted), snapshot, {"dir": DIRS, "file": FILES})
    return [p.operation for p in outcome.value.operations]


def file(dir: str, name: str) -> Wanted[File]:
    return Wanted(FILES, File(dir, name), ACME)


def test_an_operation_waits_for_what_another_type_provides() -> None:
    ops = both([file("c", "y"), want("c")], {}, {})
    assert ops == [Make(Dir("c")), Put(File("c", "y"))]


def test_a_live_object_follows_another_types_rename_so_is_paired_where_it_will_be() -> None:
    ops = both([want("b", former=["a"]), file("b", "x")], {"a": Dir("a")}, {"a/x": File("a", "x")})
    assert ops == [Rename("a", "b")]


def test_what_nobody_wants_is_removed_where_it_will_be_once_renames_have_run() -> None:
    ops = both([want("b", former=["a"])], {"a": Dir("a")}, {"a/x": File("a", "x")})
    assert ops == [Rename("a", "b"), Unlink(File("b", "x"))]


def test_what_is_within_something_removed_goes_with_it_so_only_the_outermost_is_removed() -> None:
    dirs = {"a": Dir("a"), "b": Dir("b", parent="a"), "c": Dir("c", parent="b"), "d": Dir("d")}
    ops = both([want("d")], dirs, {"b/x": File("b", "x"), "d/y": File("d", "y")})
    assert ops == [Drop("a"), Unlink(File("d", "y"))]


def all_to_z(live: Dir, renames: Mapping[str, Mapping[str, str]]) -> Dir:
    return replace(live, name="z")


def test_two_live_objects_following_to_one_address_are_a_bug_in_their_type() -> None:
    buggy = replace(DIRS, follow=all_to_z)
    snapshot = Snapshot("acme", {"dir": {"a": Dir("a"), "b": Dir("b")}})
    with pytest.raises(ValueError, match="both be at z"):
        reconcile((), snapshot, {"dir": buggy})


def test_what_is_spared_is_never_removed_though_nobody_wants_it() -> None:
    snapshot = Snapshot("acme", {"dir": {"runner": Dir("runner"), "gone": Dir("gone")}})
    outcome = reconcile((), snapshot, {"dir": DIRS}, spared=frozenset({("dir", "runner")}))
    assert [p.operation for p in outcome.value.operations] == [Drop("gone")]


def tracked(live: Dir) -> bool:
    return live.name != "untracked"


def test_a_live_object_its_type_says_isnt_removable_is_left_alone() -> None:
    keeping = replace(DIRS, removable=tracked)
    snapshot = Snapshot("acme", {"dir": {"untracked": Dir("untracked"), "gone": Dir("gone")}})
    outcome = reconcile((), snapshot, {"dir": keeping})
    assert [p.operation for p in outcome.value.operations] == [Drop("gone")]


def test_what_holds_something_not_removable_is_kept_with_a_warning_as_is_what_holds_that() -> None:
    keeping = replace(DIRS, removable=tracked)
    dirs = {
        "a": Dir("a"),
        "b": Dir("b", parent="a"),
        "untracked": Dir("untracked", parent="b"),
        "c": Dir("c"),
    }
    outcome = reconcile((), Snapshot("acme", {"dir": dirs}), {"dir": keeping}, root=ACME)
    assert [p.operation for p in outcome.value.operations] == [Drop("c")]
    assert [(f.code, f.node, dict(f.params)) for f in outcome.findings] == [
        (Code.REMOVAL_WITHHELD, ACME, {"kind": "dir", "address": "b", "held": "dir untracked"}),
        (Code.REMOVAL_WITHHELD, ACME, {"kind": "dir", "address": "a", "held": "dir b"}),
    ]


def untracked_ones(live: Dir) -> bool:
    return not live.name.startswith("untracked")


def test_a_container_kept_for_several_objects_is_one_warning_naming_them_all() -> None:
    keeping = replace(DIRS, removable=untracked_ones)
    dirs = {
        "a": Dir("a"),
        "untracked-1": Dir("untracked-1", parent="a"),
        "untracked-2": Dir("untracked-2", parent="a"),
        "b": Dir("b", parent="a"),
    }
    outcome = reconcile((), Snapshot("acme", {"dir": dirs}), {"dir": keeping}, root=ACME)
    assert [p.operation for p in outcome.value.operations] == [
        Drop("b")
    ]  # a stays, so b goes alone
    assert [dict(f.params) for f in outcome.findings] == [
        {"kind": "dir", "address": "a", "held": "dir untracked-1, dir untracked-2"}
    ]
