"""Whose each live repo is: the object's whose node owns it, by the IDs and handles in marks, read
from the org down, and what each declared repo's marks will name as its owner."""

from collections.abc import Sequence

import pytest
from tests.support.repo import RUN, TREE_ID, repo

from treepos.core.paths import NodePath
from treepos.framework.tree import Own, Wanted, declarers
from treepos.github.repository.address import by_address
from treepos.github.repository.marks import Marks
from treepos.github.repository.model import Repo
from treepos.github.repository.object_type import REPOSITORY_TYPE
from treepos.github.repository.own import with_owners
from treepos.github.repository.owner import ORG, PendingOwner, name_of, parse, value_of
from treepos.github.values.marks import Status

ACME = NodePath(("acme",))
DATA, ML = ACME.child("data"), ACME.child("data").child("ml")


def declared(
    handle: str, node: NodePath, name: str, *former: str, declares: NodePath | None = None
) -> Wanted[Repo]:
    """The repo `name` as `handle` in `node`, with its `former` addresses; `declares` is the node
    its config is, if it's one."""
    model = repo(name, marks=Marks(TREE_ID, None, handle))
    return Wanted(REPOSITORY_TYPE, model, node, former=former, declares=declares)


def live(name: str, id: int, owner: str, handle: str, status: Status = "managed") -> Repo:
    return repo(name, id=id, marks=Marks(TREE_ID, parse(owner), handle, status))


def own(wanted: Sequence[Wanted[Repo]], *repos: Repo) -> list[tuple[str, bool] | None]:
    """Each wanted repo's own: its address, and whether that's sure."""
    found = with_owners(wanted, declarers(wanted), by_address(repos), run=RUN)
    return [None if w.own is None else (w.own.address, w.own.sure) for w in found]


def owners(wanted: Sequence[Wanted[Repo]], *repos: Repo) -> list[tuple[str | None, str | None]]:
    """The owner each wanted repo is to be marked with: GitHub's value, none while it's to be
    made, and its name."""
    found = with_owners(wanted, declarers(wanted), by_address(repos), run=RUN)
    owners = [o for w in found if w.model.marks is not None and (o := w.model.marks.owner)]
    assert len(owners) == len(found)
    return [(None if isinstance(o, PendingOwner) else value_of(o), name_of(o)) for o in owners]


TEAM = declared("data", ACME, "data", declares=DATA)


def test_an_objects_own_is_the_one_its_node_owns_with_its_handle_whatever_its_name() -> None:
    wanted = [TEAM, declared("etl", DATA, "pipeline")]
    assert own(wanted, live("Data", 7, "org", "data"), live("etl", 8, "7", "etl")) == [
        ("data", True),
        ("etl", True),
    ]


def test_a_repo_with_a_handle_no_object_there_has_is_the_own_of_the_one_declaring_its_name() -> (
    None
):
    wanted = [declared("new", ACME, "web"), declared("newer", ACME, "site", "docs")]
    repos = live("web", 7, "org", "old"), live("docs", 8, "org", "older")
    assert own(wanted, *repos) == [("web", True), ("docs", True)]


def test_a_repo_with_anothers_handle_isnt_the_own_of_one_declaring_its_name() -> None:
    wanted = [declared("new", ACME, "web"), declared("old", ACME, "site")]
    assert own(wanted, live("web", 7, "org", "old")) == [None, ("web", True)]


def test_of_two_with_one_handle_its_own_is_the_one_under_its_name_and_the_others_is_the_other() -> (
    None
):
    # an apply that made `site` as `web` and stopped before it marked the old `web` anew leaves this
    wanted = [declared("web", ACME, "site"), declared("old", ACME, "web")]
    repos = live("web", 7, "org", "web"), live("site", 8, "org", "web")
    assert own(wanted, *repos) == [("site", True), ("web", True)]


def test_nothing_the_tree_doesnt_manage_is_anyones_own() -> None:
    wanted = [declared("web", ACME, "web"), declared("api", ACME, "api"), declared("x", ACME, "x")]
    repos = live("web", 7, "org", "web", "removed"), repo("api", id=8)
    other = repo("x", id=9, marks=Marks("another-tree", ORG, "x"))
    assert own(wanted, *repos, other) == [None, None, None]


def test_what_a_node_owns_isnt_sure_while_its_own_repo_is_anothers() -> None:
    # ml is moving from the org to data
    wanted = [TEAM, declared("ml", DATA, "ml", declares=ML), declared("models", ML, "models")]
    repos = (
        live("data", 7, "org", "data"),
        live("ml", 8, "org", "ml"),
        live("models", 9, "8", "models"),
    )
    assert own(wanted, *repos) == [("data", True), None, ("models", False)]


def test_nothing_below_a_node_that_isnt_sure_is_sure_at_any_depth() -> None:
    # another node declares data, with a config that names everything below it
    docs, taken = ACME.child("docs"), ACME.child("docs").child("data")
    wanted = [
        declared("docs", ACME, "docs", declares=docs),
        declared("data", docs, "data", declares=taken),
        declared("ml", taken, "ml", declares=taken.child("ml")),
        declared("models", taken.child("ml"), "models"),
    ]
    repos = (
        live("docs", 6, "org", "docs"),
        live("data", 7, "org", "data"),
        live("ml", 8, "7", "ml"),
        live("models", 9, "8", "models"),
    )
    assert own(wanted, *repos) == [("docs", True), None, ("ml", False), ("models", False)]


def test_each_is_marked_with_the_id_and_the_name_of_the_repo_whose_config_declares_it() -> None:
    wanted = [TEAM, declared("etl", DATA, "etl")]
    assert owners(wanted, live("data", 7, "org", "data")) == [("org", None), ("7", "data")]


def test_an_owner_the_plan_claims_or_takes_over_has_its_id_already() -> None:
    renamed = declared("data", ACME, "data", "old-data", declares=DATA)
    assert owners([renamed, declared("etl", DATA, "etl")], repo("old-data", id=7))[1] == (
        "7",
        "data",
    )


def test_an_owner_the_plan_has_yet_to_make_is_named_without_an_id() -> None:
    wanted = [TEAM, declared("ml", DATA, "ml", declares=ML), declared("models", ML, "models")]
    assert owners(wanted) == [("org", None), (None, "data"), (None, "ml")]


def test_a_repo_that_opens_no_node_owns_nothing_and_its_own_is_found_all_the_same() -> None:
    web = declared("web", ACME, "web")
    [found] = with_owners(
        [web], declarers([web]), by_address([live("web", 7, "org", "web")]), run=RUN
    )
    assert found.own == Own("web", sure=True)


def test_a_declared_repo_with_no_marks_is_a_bug() -> None:
    unmarked = Wanted(REPOSITORY_TYPE, repo("web"), ACME)
    with pytest.raises(ValueError, match="has no marks"):
        with_owners([unmarked], declarers([unmarked]), {}, RUN)
