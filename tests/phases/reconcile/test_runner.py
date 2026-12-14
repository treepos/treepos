"""Reconcile: what's wanted against what's live, paired by address, as ordered operations."""

from collections.abc import Mapping, Sequence
from collections.abc import Set as AbstractSet
from dataclasses import dataclass, replace
from typing import Any

import pytest
from tests.support.toy_type import RUN, toy_type

from treepos.core.codes import Code
from treepos.core.findings import Finding
from treepos.core.live import Unknown
from treepos.core.paths import NodePath
from treepos.framework.notice import Notice
from treepos.framework.object_type import ObjectType, Seen, Spared
from treepos.framework.run import Run
from treepos.framework.tree import Own, Wanted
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


def remove(lives: Sequence[Dir], run: Run) -> tuple[Any, ...]:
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


DIRS: ObjectType[Dir, Any] = toy_type(
    "dir",
    lambda d: d.name,
    diff,
    remove=remove,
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
        tuple(wanted), Snapshot("acme", {"dir": live}), {"dir": DIRS}, findings=findings, run=RUN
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
    outcome = reconcile(wanted, snapshot, {"dir": DIRS}, run=RUN)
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


def test_a_held_node_says_what_held_it_and_a_warning_holds_nothing() -> None:
    found = (Finding(Code.SCHEMA_INVALID, SUB), Finding(Code.NODE_HELD, OTHER))
    outcome = reconcile(
        (want("b", OTHER),), Snapshot("acme", {"dir": {}}), {"dir": DIRS}, findings=found, run=RUN
    )
    [held] = outcome.findings
    assert outcome.value.held == {SUB: (Code.SCHEMA_INVALID,)}
    assert (held.code, held.node, dict(held.params)) == (
        Code.NODE_HELD,
        SUB,
        {"codes": "schema_invalid"},
    )
    assert [p.operation for p in outcome.value.operations] == [Make(Dir("b"))]


def test_a_live_object_another_declares_isnt_taken_by_a_rename_which_is_an_error() -> None:
    ops, findings = plan([want("b", SUB, former=["a"]), want("a")], {"a": Dir("a", size=1)})
    assert ops == [Resize("a", 0)]
    assert findings == [(Code.NAME_CLAIMED_TWICE, SUB), (Code.NODE_HELD, SUB)]


def test_nothing_is_planned_for_a_held_node_and_nothing_is_removed_while_any_is_held() -> None:
    held = (Finding(Code.SCHEMA_INVALID, SUB),)
    ops, findings = plan(
        [want("a", size=1), want("b", SUB, size=2)], {"gone": Dir("gone")}, findings=held
    )
    assert ops == [Make(Dir("a", size=1))]
    assert findings == [(Code.NODE_HELD, SUB)]


def test_nothing_is_planned_for_an_object_whose_settings_are_written_in_a_held_node() -> None:
    held = (Finding(Code.POLICY_VIOLATION, SUB),)
    wanted = [want("a", size=1), replace(want("b", size=2), declares=SUB)]
    ops, _ = plan(wanted, {"b": Dir("b", size=1)}, findings=held)
    assert ops == [Make(Dir("a", size=1))]


def test_an_object_not_built_whole_is_left_as_it_is_and_nothing_is_removed() -> None:
    wanted = [want("a", size=1), replace(want("b"), whole=False)]
    ops, _ = plan(wanted, {"b": Dir("b", size=1), "gone": Dir("gone")})
    assert ops == [Make(Dir("a", size=1))]


@pytest.mark.parametrize(
    ("child", "live"),
    [([want("child", parent="a")], {}), ([], {"child": Dir("child", parent="a")})],
    ids=["planned", "live"],
)
def test_an_object_with_another_of_its_type_within_it_is_wanted_as_a_parent(
    child: list[Wanted[Any]], live: dict[str, Dir]
) -> None:
    def grown(parent: Dir) -> Dir:
        return replace(parent, size=9)

    growing = replace(DIRS, as_parent=grown)
    wanted = [replace(w, type=growing) for w in (want("a"), want("b"), *child)]
    snapshot = Snapshot("acme", {"dir": {"a": Dir("a"), "b": Dir("b"), **live}})
    operations = reconcile(wanted, snapshot, {"dir": growing}, run=RUN).value.operations
    assert [p.operation for p in operations if isinstance(p.operation, Resize)] == [Resize("a", 9)]


def test_a_type_github_couldnt_be_read_for_plans_nothing() -> None:
    ops, _ = plan([want("a")], Unknown("502"))
    assert ops == []


def test_a_hold_on_the_org_plans_nothing_at_all() -> None:
    held = (Finding(Code.LIVE_UNREADABLE, ACME, {"type": "repo", "reason": "502"}),)
    ops, findings = plan([want("a", SUB)], {"gone": Dir("gone")}, findings=held)
    assert (ops, findings) == ([], [(Code.NODE_HELD, ACME)])


def test_a_held_objects_live_one_isnt_taken_by_anothers_former_address() -> None:
    held = (Finding(Code.SCHEMA_INVALID, SUB),)
    wanted = [want("a", SUB), want("b", OTHER, former=["a"])]
    ops, findings = plan(wanted, {"a": Dir("a")}, findings=held)
    assert ops == []
    assert findings[0] == (Code.NAME_CLAIMED_TWICE, OTHER)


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


FILES: ObjectType[File, Any] = toy_type(
    "file",
    lambda f: f"{f.dir}/{f.name}",
    lambda desired, live: () if live else (Put(desired),),
    remove=lambda lives, run: tuple(Unlink(f) for f in lives),
    needs=lambda op: (("dir", op.file.dir),) if isinstance(op, Put) else (),
    follow=lambda live, renames: replace(live, dir=renames.get("dir", {}).get(live.dir, live.dir)),
    within=lambda f: (("dir", f.dir),),
)


def both(wanted: list[Wanted[Any]], dirs: dict[str, Dir], files: dict[str, File]) -> list[Any]:
    snapshot = Snapshot("acme", {"dir": dirs, "file": files})
    outcome = reconcile(tuple(wanted), snapshot, {"dir": DIRS, "file": FILES}, run=RUN)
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
        reconcile((), snapshot, {"dir": buggy}, run=RUN)


BARRED = frozenset({("dir", "barred"), ("dir", "nowhere")})


def test_what_is_barred_is_removed_first_waiting_for_nothing_and_once() -> None:
    live = {"gone": Dir("gone"), "barred": Dir("barred"), "in": Dir("in", parent="barred")}
    outcome = reconcile(
        (want("a"),), Snapshot("acme", {"dir": live}), {"dir": DIRS}, barred=BARRED, run=RUN
    )
    assert [(p.operation, p.needs) for p in outcome.value.operations] == [
        (Drop("barred"), ()),
        (Make(Dir("a")), ()),
        (Drop("gone"), (0, 1)),
    ]


@pytest.mark.parametrize("node", [ACME, SUB])
def test_what_is_barred_is_removed_and_nothing_else_while_any_node_is_held(node: NodePath) -> None:
    live = {"gone": Dir("gone"), "barred": Dir("barred")}
    outcome = reconcile(
        (),
        Snapshot("acme", {"dir": live}),
        {"dir": DIRS},
        findings=(Finding(Code.SCHEMA_INVALID, node),),
        barred=BARRED,
        run=RUN,
    )
    assert [p.operation for p in outcome.value.operations] == [Drop("barred")]


def spare_barred(live: Mapping[str, Dir], declared: AbstractSet[str], run: Run) -> Spared:
    return Spared(frozenset({"barred"}))


def test_what_a_type_spares_isnt_removed_though_its_barred() -> None:
    sparing = replace(DIRS, spare=spare_barred)
    snapshot = Snapshot("acme", {"dir": {"barred": Dir("barred")}})
    outcome = reconcile((), snapshot, {"dir": sparing}, barred=BARRED, run=RUN)
    assert outcome.value.operations == ()


def test_nothing_barred_is_removed_of_a_type_github_couldnt_be_read_for() -> None:
    snapshot = Snapshot("acme", {"dir": Unknown("502")})
    assert reconcile((), snapshot, {"dir": DIRS}, barred=BARRED, run=RUN).value.operations == ()


ROOT = NodePath(())
X = File("d", "x")


def removals(
    *wanted: Wanted[Any], held: NodePath | None = None, files: ObjectType[File, Any] = FILES
) -> list[tuple[Any, tuple[int, ...]]]:
    """What's removed of dir gone and file d/x, nobody wanting either, in dir d, which acme wants
    and acme alone wants files, while `held` is: each removal with the changes it waits for."""
    live = {"dir": {"d": Dir("d"), "gone": Dir("gone")}, "file": {"d/x": X}}
    outcome = reconcile(
        (want("d"), *wanted),
        Snapshot("acme", live),
        {"dir": DIRS, "file": files},
        findings=() if held is None else (Finding(Code.SCHEMA_INVALID, held),),
        wanted_alone={"file": ACME},
        run=RUN,
    )
    removing = (Drop, Unlink)
    return [
        (p.operation, p.needs)
        for p in outcome.value.operations
        if isinstance(p.operation, removing)
    ]


def test_what_one_node_alone_wants_is_removed_while_only_another_node_is_held() -> None:
    assert removals(held=SUB) == [(Unlink(X), ())]


def test_what_one_node_alone_wants_is_removed_with_the_rest_while_nothing_is_held() -> None:
    assert removals() == [(Drop("gone"), ()), (Unlink(X), ())]


@pytest.mark.parametrize("node", [ACME, ROOT])
def test_what_one_node_alone_wants_isnt_removed_while_that_node_is_held(node: NodePath) -> None:
    assert removals(held=node) == []


def test_what_one_node_alone_wants_isnt_removed_while_one_of_it_isnt_whole() -> None:
    assert removals(replace(file("d", "y"), whole=False)) == []


@pytest.mark.parametrize("node", [ACME, SUB], ids=["that node", "another node"])
def test_what_one_node_alone_wants_is_removed_though_something_else_isnt_whole(
    node: NodePath,
) -> None:
    assert removals(replace(want("s", node), whole=False)) == [(Unlink(X), ())]


def test_what_one_node_alone_wants_isnt_removed_while_its_settings_are_in_a_held_node() -> None:
    assert removals(replace(file("d", "x"), declares=SUB), held=SUB) == []


def every(file: File, run: Run) -> bool:
    return True


def test_what_one_node_alone_wants_isnt_removed_while_one_of_it_waits_for_its_owner() -> None:
    owned = replace(FILES, managed=every)
    assert removals(Wanted(owned, X, ACME), held=SUB, files=owned) == []


def test_what_one_node_alone_wants_isnt_removed_while_another_wants_one_which_is_a_bug() -> None:
    assert removals(replace(file("d", "y"), node=SUB), held=OTHER) == []


def test_what_one_node_alone_wants_is_removed_after_every_change() -> None:
    assert removals(file("d", "y"), held=SUB) == [(Unlink(X), (0,))]


def told(desired: Dir, live: Dir | None, unwanted: Sequence[Dir], run: Run) -> tuple[Notice, ...]:
    return () if live is None else (Notice(Code.REPO_CLAIMED, {"name": live.name}),)


def left_over(
    desired: Dir, live: Dir | None, unwanted: Sequence[Dir], run: Run
) -> tuple[Notice, ...]:
    return tuple(Notice(Code.REPO_REPLACED, {"old": d.name, "new": desired.name}) for d in unwanted)


def spare_runner(live: Mapping[str, Dir], declared: AbstractSet[str], run: Run) -> Spared:
    """The dir `runner`, spared, with a notice of what's declared, as a type tells the root."""
    told = Notice(Code.RUNNER_REPO_UNDECLARED, {"name": ",".join(sorted(declared))})
    return Spared(frozenset({"runner"}) & set(live), (told,))


def test_what_a_type_spares_is_never_removed_and_its_notices_are_the_roots_first() -> None:
    sparing = replace(DIRS, spare=spare_runner)
    live = {name: Dir(name) for name in ("a", "old", "own", "runner", "gone")}
    wanted = [
        Wanted(sparing, Dir("a"), ACME),
        Wanted(sparing, Dir("new"), SUB, former=("old",)),
        Wanted(sparing, Dir("b"), SUB, own=Own("own", sure=True)),
    ]
    outcome = reconcile(wanted, Snapshot("acme", {"dir": live}), {"dir": sparing}, run=RUN)
    assert [p.operation for p in outcome.value.operations] == [Rename("old", "new"), Drop("gone")]
    first = outcome.findings[0]
    assert (first.code, first.node, dict(first.params)) == (
        Code.RUNNER_REPO_UNDECLARED,
        RUN.root,
        {"name": "a,old,own"},
    )


def owning(
    wanted: Sequence[Wanted[Dir]],
    declared_by: Sequence[int | None],
    live: Mapping[str, Dir],
    run: Run,
) -> tuple[Wanted[Dir], ...]:
    """Each wanted dir's own: the live dir with its name upper-cased, where there's one."""
    return tuple(
        replace(w, own=Own(w.model.name.upper(), sure=True)) if w.model.name.upper() in live else w
        for w in wanted
    )


def test_a_type_says_what_each_wanted_one_owns_already_before_anything_is_paired() -> None:
    owned = replace(DIRS, own=owning)
    live = {"WEB": Dir("WEB"), "web": Dir("web")}
    outcome = reconcile(
        [Wanted(owned, Dir("web"), ACME)], Snapshot("acme", {"dir": live}), {"dir": owned}, run=RUN
    )
    assert [f.code for f in outcome.findings] == [Code.NAME_CHANGED]
    assert outcome.value.operations == ()


def test_a_types_own_is_told_which_wanted_one_each_is_declared_by() -> None:
    told: list[Sequence[int | None]] = []

    def telling(
        wanted: Sequence[Wanted[Dir]],
        declared_by: Sequence[int | None],
        live: Mapping[str, Dir],
        run: Run,
    ) -> tuple[Wanted[Dir], ...]:
        told.append(declared_by)
        return tuple(wanted)

    typed = replace(DIRS, own=telling)
    wanted = [Wanted(typed, Dir("a"), ACME, declares=SUB), Wanted(typed, Dir("b"), SUB)]
    reconcile(wanted, Snapshot("acme", {"dir": {}}), {"dir": typed}, run=RUN)
    assert told == [[None, 0]]


def test_a_type_says_what_its_own_is_and_what_it_spares_only_where_it_was_read() -> None:
    def never(*asked: object) -> Any:
        raise AssertionError("asked of a type that wasn't read")

    unread = replace(DIRS, own=never, spare=never)
    snapshot = Snapshot("acme", {"dir": Unknown("no access")})
    outcome = reconcile([Wanted(unread, Dir("a"), ACME)], snapshot, {"dir": unread}, run=RUN)
    assert (outcome.value.operations, outcome.findings) == ((), ())


def test_a_type_is_told_of_the_live_objects_nobody_wants_but_for_those_never_removed() -> None:
    telling = replace(DIRS, notice=left_over, spare=spare_runner)
    live = {name: Dir(name) for name in ("a", "old", "own", "gone", "runner")}
    wanted = [
        Wanted(telling, Dir("a"), ACME),
        Wanted(telling, Dir("b"), SUB, former=("old",)),  # held, so it could still be old
        Wanted(telling, Dir("c"), SUB, own=Own("own", sure=True)),
    ]
    outcome = reconcile(
        wanted,
        Snapshot("acme", {"dir": live}),
        {"dir": telling},
        findings=[Finding(Code.SCHEMA_INVALID, SUB)],
        run=RUN,
    )
    replaced = [f for f in outcome.findings if f.code is Code.REPO_REPLACED]
    assert [f.params["old"] for f in replaced] == ["gone"]


def anyones(live: Dir, run: Run) -> bool:
    return True


def test_what_is_left_as_it_is_holds_nothing_and_its_live_one_isnt_removed() -> None:
    owning = replace(DIRS, managed=anyones)
    live = {"web": Dir("web"), "gone": Dir("gone")}
    wanted = [
        Wanted(owning, Dir("site"), ACME, own=Own("web", sure=True)),
        Wanted(owning, Dir("fine"), ACME),
    ]
    outcome = reconcile(wanted, Snapshot("acme", {"dir": live}), {"dir": owning}, run=RUN)
    assert [p.operation for p in outcome.value.operations] == [Make(Dir("fine")), Drop("gone")]
    assert [(f.code, f.node) for f in outcome.findings] == [(Code.NAME_CHANGED, ACME)]


def test_what_a_type_says_of_a_pairing_is_a_finding_beside_the_plan() -> None:
    telling = replace(DIRS, notice=told)
    live = {"a": Dir("a")}
    outcome = reconcile(
        [Wanted(telling, Dir("a"), ACME)],
        Snapshot("acme", {"dir": live}),
        {"dir": telling},
        run=RUN,
    )
    assert outcome.value.operations == ()
    assert [(f.code, f.node, dict(f.params)) for f in outcome.findings] == [
        (Code.REPO_CLAIMED, ACME, {"name": "a"})
    ]


def capped(desired: Dir, live: Seen) -> tuple[Notice, ...]:
    """A toy limit: a dir is never sized past 5 unless a live dir named `big` allows it."""
    if desired.size <= 5 or "big" in live.get("dir", {}):
        return ()
    return (Notice(Code.PLAN_LIMITATION, {"type": "dir", "name": desired.name, "problem": "x"}),)


LIMITED = replace(DIRS, limits=capped)


def test_what_asks_for_more_than_the_plan_offers_isnt_planned_but_still_isnt_removed() -> None:
    live = {"a": Dir("a", size=1), "gone": Dir("gone")}
    wanted = [Wanted(LIMITED, Dir("a", size=9), SUB), Wanted(LIMITED, Dir("b", size=3), ACME)]
    outcome = reconcile(wanted, Snapshot("acme", {"dir": live}), {"dir": LIMITED}, run=RUN)
    assert [p.operation for p in outcome.value.operations] == [
        Make(Dir("b", size=3)),
        Drop("gone"),  # a limit holds nothing, so what nobody wants is still removed
    ]
    assert [(f.code, f.node) for f in outcome.findings] == [(Code.PLAN_LIMITATION, SUB)]


def test_what_needs_an_operation_left_out_is_left_out_too_in_turn_each_an_error() -> None:
    wanted = [
        Wanted(LIMITED, Dir("p", size=9), ACME),  # refused, so p isn't made
        Wanted(LIMITED, Dir("c", parent="p"), ACME),  # made in p, so it goes
        Wanted(LIMITED, Dir("g", parent="c"), ACME),  # made in c, so it goes too
        Wanted(LIMITED, Dir("x"), ACME),
    ]
    outcome = reconcile(wanted, Snapshot("acme", {"dir": {}}), {"dir": LIMITED}, run=RUN)
    assert [p.operation for p in outcome.value.operations] == [Make(Dir("x"))]
    assert [(f.params["name"], f.params["problem"]) for f in outcome.findings] == [
        ("p", "x"),
        ("c", "it needs dir p, which isn't planned"),
        ("g", "it needs dir c, which isn't planned"),
    ]


def test_what_asks_for_more_is_refused_even_where_its_live_one_already_has_it() -> None:
    live = {"a": Dir("a", size=9)}
    wanted = [Wanted(LIMITED, Dir("a", size=9), ACME)]
    outcome = reconcile(wanted, Snapshot("acme", {"dir": live}), {"dir": LIMITED}, run=RUN)
    assert outcome.value.operations == ()  # nothing changes, and a isn't removed
    assert [f.code for f in outcome.findings] == [Code.PLAN_LIMITATION]


def test_nothing_is_told_of_the_pairing_of_what_isnt_planned() -> None:
    telling = replace(LIMITED, notice=told)
    live = {"a": Dir("a", size=1)}
    outcome = reconcile(
        [Wanted(telling, Dir("a", size=9), ACME)],
        Snapshot("acme", {"dir": live}),
        {"dir": telling},
        run=RUN,
    )
    assert [f.code for f in outcome.findings] == [Code.PLAN_LIMITATION]


@dataclass(frozen=True)
class Move:
    name: str
    parent: str | None


def moving(desired: Dir, live: Dir | None) -> tuple[Any, ...]:
    """The toy diff, and a move where the parent differs."""
    moved = live is not None and desired.parent != live.parent
    return (*diff(desired, live), *((Move(desired.name, desired.parent),) if moved else ()))


def test_the_rename_of_what_isnt_planned_isnt_followed() -> None:
    limited = replace(LIMITED, diff=moving)
    live = {"old": Dir("old"), "kid": Dir("kid", parent="old")}
    wanted = [
        Wanted(limited, Dir("new", size=9), ACME, former=("old",)),  # refused: not renamed
        Wanted(limited, Dir("kid", parent="new"), ACME),
    ]
    outcome = reconcile(wanted, Snapshot("acme", {"dir": live}), {"dir": limited}, run=RUN)
    # kid is still in old, as the rename it would follow isn't planned, so it's moved
    assert [p.operation for p in outcome.value.operations] == [Move("kid", "new")]
    assert [f.params["name"] for f in outcome.findings] == ["new"]


def test_what_a_hold_keeps_from_planning_isnt_limited_too() -> None:
    held = [Finding(Code.SCHEMA_INVALID, SUB, {"problem": "x"})]
    wanted = [Wanted(LIMITED, Dir("a", size=9), SUB)]
    outcome = reconcile(
        wanted, Snapshot("acme", {"dir": {}}), {"dir": LIMITED}, findings=held, run=RUN
    )
    assert [f.code for f in outcome.findings] == [Code.NODE_HELD]


def test_what_the_live_objects_allow_limits_nothing() -> None:
    wanted = [Wanted(LIMITED, Dir("big"), ACME), Wanted(LIMITED, Dir("b", size=9), ACME)]
    outcome = reconcile(
        wanted, Snapshot("acme", {"dir": {"big": Dir("big")}}), {"dir": LIMITED}, run=RUN
    )
    assert ([p.operation for p in outcome.value.operations], outcome.findings) == (
        [Make(Dir("b", size=9))],
        (),
    )
