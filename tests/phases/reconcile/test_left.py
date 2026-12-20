"""What's left as it is, alone, with an error: an object whose name changed on one side only, and a
change of owner while anything is held. What's within it is left with it, with no error of its
own."""

from dataclasses import dataclass
from typing import Any

from tests.support.toy_type import RUN, toy_type

from treepos.core.codes import Code
from treepos.core.paths import NodePath
from treepos.framework.object_type import ObjectType
from treepos.framework.tree import Own, Wanted
from treepos.phases.reconcile.left import Left, left

ACME = NodePath(("acme",))
DATA = ACME.child("data")


@dataclass(frozen=True)
class Dir:
    """A toy object: a directory, which may be some object's of the tree already."""

    name: str
    owned: bool = False


DIRS: ObjectType[Dir, Any] = toy_type(
    "dir", lambda d: d.name, lambda desired, live: (), managed=lambda d, run: d.owned
)


@dataclass(frozen=True)
class File:
    """A toy object within a directory, or within another file, as an attachment is."""

    name: str
    dir: str
    on: str | None = None  # the file it's attached to


FILES: ObjectType[File, Any] = toy_type(
    "file",
    lambda f: f.name,
    lambda desired, live: (),
    within=lambda f: (("dir", f.dir),) if f.on is None else (("file", f.on),),
)
TYPES: dict[str, ObjectType[Any, Any]] = {"dir": DIRS, "file": FILES}


def want(name: str, node: NodePath = ACME, **fields: Any) -> Wanted[Dir]:
    return Wanted(DIRS, Dir(name), node, **fields)


def run(wanted: list[Wanted[Any]], *live: Dir | File, settled: bool = True) -> Left:
    found: dict[str, dict[str, Any]] = {"dir": {}, "file": {}}
    for each in live:
        found["dir" if isinstance(each, Dir) else "file"][each.name] = each
    return left(wanted, found, TYPES, settled=settled, run=RUN)


def names(found: Left) -> list[str]:
    return [w.model.name for w in found.planning]


def codes(found: Left) -> list[tuple[Code, NodePath]]:
    return [(f.code, f.node) for f in found.findings]


def test_one_whose_own_has_a_name_it_doesnt_list_is_left_and_its_own_kept() -> None:
    wanted = [want("new", own=Own("web", sure=True)), want("api")]
    found = run(wanted, Dir("web", owned=True))
    assert (names(found), codes(found)) == (["api"], [(Code.NAME_CHANGED, ACME)])
    assert found.findings[0].summary == (
        "dir web is named new here, so nothing about it is changed: list web in previously to"
        " rename it on GitHub, name it web here to keep the name it has there, or give this entry a"
        " new handle if it's another dir"
    )
    assert found.kept == {("dir", "web")}


def test_where_another_has_the_name_it_wants_it_says_so_and_both_are_kept() -> None:
    found = run([want("new", own=Own("web", sure=True))], Dir("web", owned=True), Dir("new"))
    assert found.kept == {("dir", "web"), ("dir", "new")}
    assert "another dir on GitHub has that name" in found.findings[0].summary


def test_what_it_declares_below_goes_on_as_its_own_is_still_its_own() -> None:
    wanted = [want("new", own=Own("web", sure=True), declares=DATA), want("etl", DATA)]
    assert names(run(wanted, Dir("web", owned=True))) == ["etl"]


def test_its_own_under_its_name_or_a_former_one_is_never_left() -> None:
    wanted = [
        want("web", own=Own("web", sure=True)),
        want("new", former=("old",), own=Own("old", sure=True)),
    ]
    found = run(wanted, Dir("web", owned=True), Dir("old", owned=True), settled=False)
    assert (names(found), found.findings) == (["web", "new"], [])


def test_taking_over_another_objects_waits_until_everything_is_known() -> None:
    waiting = run([want("web"), want("api")], Dir("web", owned=True), settled=False)
    assert names(waiting) == ["api"]
    assert codes(waiting) == [(Code.OWNER_CHANGE_WAITING, ACME)]
    assert names(run([want("web")], Dir("web", owned=True))) == ["web"]


def test_one_that_isnt_surely_its_own_waits_too() -> None:
    unsure = want("web", own=Own("web", sure=False))
    assert names(run([unsure], Dir("web", owned=True), settled=False)) == []
    assert names(run([unsure], Dir("web", owned=True))) == ["web"]


def test_a_new_one_or_one_that_was_nobodys_never_waits() -> None:
    found = run([want("web"), want("api")], Dir("web"), settled=False)
    assert (names(found), found.findings) == (["web", "api"], [])


def test_everything_below_what_waits_waits_with_it_and_only_it_is_an_error() -> None:
    wanted = [
        want("data", declares=DATA),
        want("new", DATA),
        want("etl", DATA),
        want("models", DATA.child("ml")),
    ]
    found = run(wanted, Dir("data", owned=True), Dir("etl", owned=True), settled=False)
    assert (names(found), codes(found)) == ([], [(Code.OWNER_CHANGE_WAITING, ACME)])


def test_what_is_within_what_is_left_is_left_with_it_planned_or_live() -> None:
    wanted = [
        want("new", own=Own("web", sure=True)),
        Wanted(FILES, File("readme", "new"), ACME),
        Wanted(FILES, File("logo", "new", on="readme"), ACME),
        want("api"),
        Wanted(FILES, File("notes", "api"), ACME),
    ]
    live = (Dir("web", owned=True), File("index", "web"), File("icon", "web", on="index"))
    found = run(wanted, *live, File("todo", "api"))
    assert names(found) == ["api", "notes"]
    assert found.kept == {("dir", "web"), ("file", "index"), ("file", "icon")}


def test_what_is_within_what_waits_waits_with_it() -> None:
    wanted = [want("web"), Wanted(FILES, File("readme", "web"), ACME)]
    found = run(wanted, Dir("web", owned=True), File("index", "web"), settled=False)
    assert (names(found), found.kept) == ([], {("dir", "web"), ("file", "index")})


def test_what_is_taken_with_what_is_left_is_kept_where_it_is_live() -> None:
    readme = Wanted(FILES, File("readme", "new"), ACME, former=("intro",))
    wanted = [want("new", own=Own("web", sure=True)), want("api"), readme]
    found = run(wanted, Dir("web", owned=True), Dir("api"), File("intro", "api"))
    assert (names(found), found.kept) == (["api"], {("dir", "web"), ("file", "intro")})
