"""Repos over GitHub's API: what the reader and writer ask the client protocol, and make of it."""

from collections.abc import Mapping

import pytest

from treepos.adapters.github_api.api import ApiError, RepoData
from treepos.adapters.github_api.repos import BUSY_FOR, AloneReads, ReposReader, ReposWriter
from treepos.github.repository.marks import Marks
from treepos.github.repository.model import Placing, Repo
from treepos.github.repository.operations import (
    ArchiveRepo,
    CreateRepo,
    RestoreRepo,
    SetMarks,
    UpdateRepo,
)
from treepos.github.repository.provider import ProviderSettings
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
        alone: Mapping[str, Mapping[str, object]] | None = None,
        fails: bool = False,
    ) -> None:
        self.listed, self.fails = list(repos), fails
        self.alone = {name: dict(each) for name, each in (alone or {}).items()}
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

    def repo_settings(self, org: str, name: str) -> dict[str, object]:
        self._answer()
        self.calls.append(("read", name))
        return self.alone.get(name, {})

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
    empty = ProviderSettings(description="", homepage="")  # GitHub's null for no text
    assert ReposReader(api, TREE).read("acme") == {
        "1/api": Repo("api", "public", ("config",), False, 9, MARKS, placing=TREE, provider=empty),
        "name:web": Repo("Web", "private", (), True, 10, None, placing=TREE, provider=empty),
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


def test_a_listing_that_fails_or_two_marked_as_one_is_a_read_error() -> None:
    with pytest.raises(ReadError, match="502"):
        ReposReader(Recorded(fails=True), TREE).read("acme")
    twice = Recorded(
        API,
        RepoData(10, "api-2", "public", (), False),
        values={9: MARKS.values(), 10: MARKS.values()},
    )
    with pytest.raises(ReadError, match="both marked"):
        ReposReader(twice, TREE).read("acme")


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


class Busy(Recorded):
    """A client protocol whose repo is busy for its first `busy` writes, answering `status`."""

    def __init__(self, busy: int, status: int, message: str) -> None:
        super().__init__()
        self.busy, self.status, self.message = busy, status, message

    def update_repo(self, org: str, name: str, changes: Mapping[str, object]) -> None:
        if self.busy:
            self.busy -= 1
            raise ApiError(f"GitHub answered {self.status}: {self.message}", status=self.status)
        super().update_repo(org, name, changes)


class Clock:
    """Time that passes only when the writer waits."""

    def __init__(self) -> None:
        self.now, self.waits = 0.0, list[float]()

    def wait(self, seconds: float) -> None:
        self.waits.append(seconds)
        self.now += seconds


STILL_CHANGING = (
    "Failed to update visibility. A previous repository operation is still in progress."
)


@pytest.mark.parametrize(
    ("status", "message"), [(422, STILL_CHANGING), (409, "Conflict")], ids=["in progress", "409"]
)
def test_a_write_to_a_repo_github_is_still_changing_is_tried_again(
    status: int, message: str
) -> None:
    api, clock = Busy(2, status, message), Clock()
    ReposWriter(api, wait=clock.wait, clock=lambda: clock.now).run(
        "acme", RestoreRepo("api", expect={})
    )
    assert api.calls == [("update", "api", {"archived": False})]
    assert clock.waits == [2, 2]


def test_a_repo_still_busy_after_the_wait_is_refused() -> None:
    api, clock = Busy(100, 409, "Conflict"), Clock()
    writer = ReposWriter(api, wait=clock.wait, clock=lambda: clock.now)
    with pytest.raises(WriteRefused, match="409"):
        writer.run("acme", RestoreRepo("api", expect={}))
    assert clock.now == BUSY_FOR


def test_any_other_refusal_is_refused_at_once() -> None:
    api, clock = Busy(1, 422, "Validation Failed: name already exists"), Clock()
    writer = ReposWriter(api, wait=clock.wait, clock=lambda: clock.now)
    with pytest.raises(WriteRefused, match="already exists"):
        writer.run("acme", RestoreRepo("api", expect={}))
    assert clock.waits == []


def test_the_listed_settings_are_read_for_every_repo_and_the_rest_only_for_the_trees_own() -> None:
    listed = {"has_wiki": False, "description": None, "homepage": "https://x.test"}
    alone = {"api": {"allow_squash_merge": False, "merge_commit_title": "PR_TITLE"}}
    api = Recorded(
        RepoData(9, "api", "public", (), False, listed),
        RepoData(10, "web", "public", (), False, listed),
        values={9: MARKS.values()},
        alone=alone,
    )
    live = ReposReader(api, TREE).read("acme")
    shared = {"has_wiki": False, "description": "", "homepage": "https://x.test"}
    assert live["1/api"].provider == ProviderSettings.model_validate(shared | alone["api"])
    assert live["name:web"].provider == ProviderSettings.model_validate(shared)
    assert api.calls == [("read", "api")]


def test_a_setting_value_treepos_doesnt_know_is_a_read_error_never_unset() -> None:
    api = Recorded(RepoData(9, "api", "public", (), False, {"has_wiki": "sometimes"}))
    with pytest.raises(ReadError, match="api"):
        ReposReader(api, TREE).read("acme")


def test_an_update_sets_provider_settings_with_the_repos_own_in_one_call() -> None:
    api = Recorded()
    changes = {"visibility": "public", "has_wiki": False, "allow_squash_merge": True}
    ReposWriter(api).run("acme", UpdateRepo("api", changes=changes, expect={}))
    assert api.calls == [("update", "api", changes)]


def test_a_repo_is_made_then_given_its_provider_settings_then_its_topics() -> None:
    api = Recorded()
    wanted = ProviderSettings(has_wiki=False, delete_branch_on_merge=True)
    ReposWriter(api).run("acme", CreateRepo(Repo("api", topics=("a",), provider=wanted)))
    assert api.calls == [
        ("create", "api", "private", {}),
        ("update", "api", {"has_wiki": False, "delete_branch_on_merge": True}),
        ("topics", "api", ("a",)),
    ]


def test_a_repo_read_alone_is_read_once_until_treepos_writes_it() -> None:
    api = Recorded(
        RepoData(9, "api", "public", (), False),
        RepoData(10, "web", "public", (), False),
        values={9: MARKS.values(), 10: Marks("1", "1", "web").values()},
    )
    alone = AloneReads()
    reader, writer = ReposReader(api, TREE, alone), ReposWriter(api, alone=alone)
    reader.read("acme")
    reader.read("acme")
    writer.run("acme", UpdateRepo("api", changes={"has_wiki": False}, expect={}))
    reader.read("acme")
    assert [call for call in api.calls if call[0] == "read"] == [
        ("read", "api"),
        ("read", "web"),
        ("read", "api"),
    ]
