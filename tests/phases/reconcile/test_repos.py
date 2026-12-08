"""Reconcile, for repos: a repo moves to the object that declares its name once nobody declares the
one its marks name, and neither moves nor is replaced while something is held."""

import pytest
from tests.support.repo import TREE, TREE_ID, repo

from treepos.core.codes import Code
from treepos.core.findings import Finding
from treepos.core.outcome import Outcome
from treepos.core.paths import NodePath
from treepos.framework.tree import Wanted
from treepos.github.repository.address import address, former
from treepos.github.repository.marks import Marks
from treepos.github.repository.model import Repo
from treepos.github.repository.object_type import REPOSITORY_TYPE
from treepos.github.repository.operations import ArchiveRepo, CreateRepo, SetMarks, UpdateRepo
from treepos.phases.observe.runner import Snapshot
from treepos.phases.reconcile.plan import Plan
from treepos.phases.reconcile.runner import reconcile

ACME, PLATFORM, BROKEN = (NodePath(("acme", *below)) for below in ((), ("platform",), ("broken",)))
NODE_IDS = {ACME: TREE_ID, PLATFORM: f"{TREE_ID}/platform"}


def marks(node: NodePath, handle: str) -> Marks:
    return Marks(TREE_ID, NODE_IDS[node], handle)


def declared(name: str, node: NodePath, handle: str, *previously: str) -> Wanted[Repo]:
    model = repo(name, marks=marks(node, handle), previously=previously, placing=TREE)
    return Wanted(REPOSITORY_TYPE, model, node, former=former((name, *previously)))


def live(name: str, node: NodePath, handle: str, id: int = 1) -> Repo:
    return repo(name, marks=marks(node, handle), id=id, placing=TREE)


def plan(
    wanted: list[Wanted[Repo]], repos: list[Repo], *, held: bool = False, spared: str | None = None
) -> Outcome[Plan]:
    return reconcile(
        wanted,
        Snapshot("acme", {"repository": {address(each): each for each in repos}}),
        {"repository": REPOSITORY_TYPE},
        findings=(Finding(Code.REF_UNREADABLE, BROKEN),) if held else (),
        spared=frozenset() if spared is None else frozenset({("repository", spared)}),
    )


@pytest.mark.parametrize(
    ("node", "handle"),
    [(PLATFORM, "web"), (ACME, "site")],
    ids=["declared by another node", "its handle changed"],
)
def test_a_repo_whose_object_is_gone_moves_to_the_one_declaring_its_name(
    node: NodePath, handle: str
) -> None:
    found = plan([declared("web", node, handle)], [live("web", ACME, "web")])
    expect = {"id": 1, "marks": marks(ACME, "web")}
    assert [p.operation for p in found.value.operations] == [
        SetMarks("web", marks(node, handle), expect=expect)
    ]
    assert found.findings == ()


def test_a_repo_moves_and_is_renamed_in_one_plan() -> None:
    found = plan([declared("site", PLATFORM, "site", "web")], [live("web", ACME, "web")])
    first, second = (p.operation for p in found.value.operations)
    assert isinstance(first, SetMarks)
    assert isinstance(second, UpdateRepo)
    assert second.changes == {"name": "site"}


def test_a_move_waits_while_anything_is_held_alone_and_nothing_of_it_is_planned() -> None:
    wanted = [declared("web", PLATFORM, "web"), declared("api", PLATFORM, "api")]
    found = plan(wanted, [live("web", ACME, "web")], held=True)
    [made] = (p.operation for p in found.value.operations)
    assert isinstance(made, CreateRepo)
    assert made.repo.name == "api"
    assert [(f.code, f.node) for f in found.findings] == [
        (Code.MOVE_WAITING, PLATFORM),
        (Code.NODE_HELD, BROKEN),
    ]


def test_a_replacement_waits_while_anything_is_held_as_it_archives_a_repo() -> None:
    wanted = [declared("web-v2", PLATFORM, "web")]
    repos = [live("web", PLATFORM, "web")]
    replaced = plan(wanted, repos)
    assert [type(p.operation) for p in replaced.value.operations] == [ArchiveRepo, CreateRepo]
    waiting = plan(wanted, repos, held=True)
    assert waiting.value.operations == ()
    assert [(f.code, f.node) for f in waiting.findings] == [
        (Code.REPLACEMENT_WAITING, PLATFORM),
        (Code.NODE_HELD, BROKEN),
    ]


def test_a_repo_declared_elsewhere_isnt_archived_by_its_own_objects_replacement() -> None:
    wanted = [declared("web-v2", ACME, "web"), declared("web", PLATFORM, "web")]
    found = plan(wanted, [live("web", ACME, "web")])
    assert found.value.operations == ()
    assert [(f.code, f.node) for f in found.findings] == [
        (Code.NAME_CLAIMED_TWICE, PLATFORM),
        (Code.REPLACEMENT_WAITING, ACME),
        (Code.NODE_HELD, PLATFORM),
    ]


def test_a_repo_still_declared_where_its_marks_say_stays_and_the_newcomer_is_held() -> None:
    wanted = [declared("web", PLATFORM, "web"), declared("web", ACME, "web")]
    found = plan(wanted, [live("web", ACME, "web")])
    assert found.value.operations == ()
    assert [(f.code, f.node) for f in found.findings] == [
        (Code.NAME_CLAIMED_TWICE, PLATFORM),
        (Code.NODE_HELD, PLATFORM),
    ]


def test_an_object_with_a_repo_of_its_own_never_takes_another() -> None:
    # it would leave two repos under one object's marks if the apply stopped between them
    repos = [live("old", PLATFORM, "web", 1), live("web", ACME, "web", 2)]
    found = plan([declared("web", PLATFORM, "web")], repos)
    assert found.value.operations == ()
    assert [f.code for f in found.findings] == [Code.NAME_TAKEN_LIVE, Code.NODE_HELD]


def test_a_marked_repo_nobody_declares_by_marks_or_name_is_archived_unless_spared() -> None:
    repos = [live("web", ACME, "web", 1), live("runner", ACME, "runner", 2)]
    found = plan([], repos, spared=address(repos[1]))
    [archived] = (p.operation for p in found.value.operations)
    assert isinstance(archived, ArchiveRepo)
    assert archived.name == "web"
