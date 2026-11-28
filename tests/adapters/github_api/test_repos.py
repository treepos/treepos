"""Repos over GitHub's API: what the reader and writer ask the client protocol, and make of it."""

from collections.abc import Mapping

import pytest

from treepos.adapters.github_api.api import ApiError, RepoData
from treepos.adapters.github_api.repos import ReposReader, ReposWriter
from treepos.github.repository.marks import Marks
from treepos.github.repository.model import Placing, Repo
from treepos.github.repository.operations import (
    ArchiveRepo,
    CreateRepo,
    RestoreRepo,
    SetMarks,
    UpdateRepo,
)
from treepos.ports.github import ReadError, WriteRefused

TREE = Placing("1", "1")
MARKS = Marks("1", "1", "api")
API = RepoData(9, "api", "public", ("config",), False)


class Recorded:
    """A client protocol answering from a list of repos and their property values, recording each
    write."""

    def __init__(
        self,
        *repos: RepoData,
        values: Mapping[int, Mapping[str, str | tuple[str, ...]]] | None = None,
        fails: bool = False,
    ) -> None:
        self.listed, self.fails = list(repos), fails
        self.values = {id: dict(each) for id, each in (values or {}).items()}
        self.calls = list[tuple[object, ...]]()

    def _answer(self) -> None:
        if self.fails:
            raise ApiError("GitHub answered 502: Bad Gateway", status=502)

    def repos(self, org: str) -> list[RepoData]:
        self._answer()
        return self.listed

    def property_values(self, org: str) -> dict[int, dict[str, str | tuple[str, ...]]]:
        self._answer()
        return self.values

    def create_repo(
        self, org: str, *, name: str, visibility: str, properties: Mapping[str, str]
    ) -> None:
        self._answer()
        self.calls.append(("create", name, visibility, dict(properties)))

    def update_repo(self, org: str, name: str, changes: Mapping[str, object]) -> None:
        self._answer()
        self.calls.append(("update", name, dict(changes)))

    def set_topics(self, org: str, name: str, topics: tuple[str, ...]) -> None:
        self._answer()
        self.calls.append(("topics", name, topics))

    def set_properties(self, org: str, name: str, values: Mapping[str, str]) -> None:
        self._answer()
        self.calls.append(("mark", name, dict(values)))


def test_each_repo_is_read_with_its_settings_and_marks_placed_for_the_tree() -> None:
    api = Recorded(API, RepoData(10, "Web", "private", (), True), values={9: MARKS.values()})
    assert ReposReader(api, TREE).read("acme") == {
        "1/api": Repo("api", "public", ("config",), False, 9, MARKS, placing=TREE),
        "name:web": Repo("Web", "private", (), True, 10, None, placing=TREE),
    }


@pytest.mark.parametrize(
    "values",
    [
        {"treepos_tree": "1"},
        MARKS.values() | {"treepos_marks": "2"},
        MARKS.values() | {"treepos_status": "lost"},
    ],
    ids=["some marks only", "another format", "a status it can't read"],
)
def test_marks_that_cant_be_read_are_a_read_error_never_unmarked(values: dict[str, str]) -> None:
    with pytest.raises(ReadError, match="marks can't be read"):
        ReposReader(Recorded(API, values={9: values}), TREE).read("acme")


def test_a_mark_holding_several_values_cant_be_read() -> None:
    values: dict[str, str | tuple[str, ...]] = {**MARKS.values(), "treepos_status": ("managed",)}
    with pytest.raises(ReadError, match="treepos_status hold several values"):
        ReposReader(Recorded(API, values={9: values}), TREE).read("acme")


def test_other_properties_are_no_marks() -> None:
    api = Recorded(API, values={9: {"team": "platform"}})
    assert ReposReader(api, TREE).read("acme")["name:api"].marks is None


def test_a_listing_that_fails_two_marked_as_one_or_no_tree_is_a_read_error() -> None:
    with pytest.raises(ReadError, match="502"):
        ReposReader(Recorded(fails=True), TREE).read("acme")
    twice = Recorded(
        API,
        RepoData(10, "api-2", "public", (), False),
        values={9: MARKS.values(), 10: MARKS.values()},
    )
    with pytest.raises(ReadError, match="both marked"):
        ReposReader(twice, TREE).read("acme")
    with pytest.raises(ReadError, match="--runner-repo"):
        ReposReader(Recorded(API), None).read("acme")


def test_a_visibility_treepos_doesnt_know_is_a_read_error() -> None:
    with pytest.raises(ReadError, match="visibility"):
        ReposReader(Recorded(RepoData(9, "api", "secret", (), False)), TREE).read("acme")


def test_a_repo_is_made_with_its_marks_then_given_its_topics() -> None:
    api = Recorded()
    ReposWriter(api).run("acme", CreateRepo(Repo("api", "public", ("config",), marks=MARKS)))
    assert api.calls == [
        ("create", "api", "public", MARKS.values()),
        ("topics", "api", ("config",)),
    ]


def test_an_update_renames_then_sets_topics_under_the_new_name() -> None:
    api = Recorded()
    changes = {"name": "platform-api", "visibility": "private", "topics": ("a",)}
    ReposWriter(api).run("acme", UpdateRepo("api", changes=changes, expect={}))
    assert api.calls == [
        ("update", "api", {"name": "platform-api", "visibility": "private"}),
        ("topics", "platform-api", ("a",)),
    ]


def test_an_archive_marks_the_repo_first_and_a_restore_unarchives_it() -> None:
    api = Recorded()
    removed = Marks("1", "1", "api", "removed")
    writer = ReposWriter(api)
    writer.run("acme", ArchiveRepo("api", removed, expect={}))
    writer.run("acme", RestoreRepo("api", expect={}))
    writer.run("acme", SetMarks("api", MARKS, expect={}))
    assert api.calls == [
        ("mark", "api", removed.values()),
        ("update", "api", {"archived": True}),
        ("update", "api", {"archived": False}),
        ("mark", "api", MARKS.values()),
    ]


def test_a_write_github_refuses_is_refused_naming_the_repo() -> None:
    with pytest.raises(WriteRefused, match="repo api in acme: GitHub answered 502"):
        ReposWriter(Recorded(fails=True)).run("acme", RestoreRepo("api", expect={}))
