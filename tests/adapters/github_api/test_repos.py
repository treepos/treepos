"""Repos over GitHub's API: the reader and writer, run over a fake of the client protocol, against
the repos contract and for what's particular to GitHub's API."""

from collections.abc import Iterable

import pytest
from tests.contracts.repos import MARKS, ORG, PLACING, REMOVED, ReposContract
from tests.support.api_errors import bad_gateway, conflict, unprocessable
from tests.support.fake_github_api import FakeGitHubApi

from treepos.adapters.github_api.api import ApiError
from treepos.adapters.github_api.repos import BUSY_FOR, AloneReads, ReposReader, ReposWriter
from treepos.github.repository.marks import PROPERTIES, Marks
from treepos.github.repository.model import Repo
from treepos.github.repository.operations import (
    ArchiveRepo,
    CreateRepo,
    RepoOperation,
    RestoreRepo,
    SetMarks,
    UpdateRepo,
)
from treepos.github.repository.provider import ProviderSettings
from treepos.ports.github import Reader, ReadError, Writer, WriteRefused


def fake_with(*repos: Repo, marked: bool = True) -> FakeGitHubApi:
    api = FakeGitHubApi(ORG)
    api.github.seed_repos(ORG, repos)
    if marked:
        api.github.properties(ORG).update(PROPERTIES)
    return api


class TestApiRepos(ReposContract):
    def make(
        self, repos: Iterable[Repo], *, marked: bool = True
    ) -> tuple[Reader[Repo], Writer[RepoOperation]]:
        api = fake_with(*repos, marked=marked)
        return ReposReader(api, PLACING), ReposWriter(api)

    def test_repos_marked_where_the_org_doesnt_define_the_marks_are_a_read_error(self) -> None:
        pytest.skip("GitHub holds no value of a property the org doesn't define, so none is read")


class Clock:
    """Time that passes only when the writer waits."""

    def __init__(self) -> None:
        self.now, self.waits = 0.0, list[float]()

    def wait(self, seconds: float) -> None:
        self.waits.append(seconds)
        self.now += seconds


def writer_over(api: FakeGitHubApi, clock: Clock) -> ReposWriter:
    return ReposWriter(api, wait=clock.wait, clock=lambda: clock.now)


# --- reading ----------------------------------------------------------------------------------


def test_a_repo_github_lists_with_no_description_is_read_with_an_empty_one() -> None:
    api = fake_with(Repo("api"))
    assert ReposReader(api, PLACING).read(ORG)["name:api"].provider.description == ""


def test_a_visibility_treepos_doesnt_know_is_a_read_error() -> None:
    api = fake_with(Repo("api"))
    api.lists_repo_as(ORG, "api", visibility="secret")
    with pytest.raises(ReadError, match="visibility"):
        ReposReader(api, PLACING).read(ORG)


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
    api = fake_with(Repo("api"))
    api.values_of(ORG, "api", values)
    with pytest.raises(ReadError, match="marks can't be read"):
        ReposReader(api, PLACING).read(ORG)


def test_a_mark_holding_several_values_cant_be_read() -> None:
    api = fake_with(Repo("api"))
    api.values_of(ORG, "api", {**MARKS.values(), "treepos_status": ("managed",)})
    with pytest.raises(ReadError, match="treepos_status hold several values"):
        ReposReader(api, PLACING).read(ORG)


def test_other_properties_are_no_marks() -> None:
    api = fake_with(Repo("api"))
    api.values_of(ORG, "api", {"team": "platform"})
    assert ReposReader(api, PLACING).read(ORG)["name:api"].marks is None


def test_a_listing_that_fails_is_a_read_error() -> None:
    api = fake_with()
    api.fail(bad_gateway())
    with pytest.raises(ReadError, match="502"):
        ReposReader(api, PLACING).read(ORG)


def test_a_setting_value_treepos_doesnt_know_is_a_read_error_never_unset() -> None:
    api = fake_with(Repo("api"))
    api.lists_repo_as(ORG, "api", settings={"has_wiki": "sometimes"})
    with pytest.raises(ReadError, match="api"):
        ReposReader(api, PLACING).read(ORG)


# --- what a read costs ------------------------------------------------------------------------


def trees_and_others_repos() -> FakeGitHubApi:
    return fake_with(
        Repo("api", marks=MARKS, provider=ProviderSettings(allow_squash_merge=False)),
        Repo("web", provider=ProviderSettings(allow_squash_merge=False)),
    )


def test_a_repo_the_tree_manages_is_read_with_the_settings_only_reading_it_alone_holds() -> None:
    live = ReposReader(trees_and_others_repos(), PLACING).read(ORG)
    assert live["1/api"].provider.allow_squash_merge is False


def test_a_repo_the_tree_doesnt_manage_is_read_without_them() -> None:
    live = ReposReader(trees_and_others_repos(), PLACING).read(ORG)
    assert live["name:web"].provider.allow_squash_merge is None


def test_only_the_repos_the_tree_manages_are_read_alone() -> None:
    api = trees_and_others_repos()
    ReposReader(api, PLACING).read(ORG)
    assert api.calls_to("repo_settings") == [("repo_settings", ORG, "api")]


def test_a_repo_read_alone_is_read_once_until_treepos_writes_it() -> None:
    web = Marks("1", "1", "web")
    api = fake_with(Repo("api", marks=MARKS), Repo("web", marks=web))
    alone = AloneReads()
    reader, writer = ReposReader(api, PLACING, alone), ReposWriter(api, alone=alone)
    reader.read(ORG)
    reader.read(ORG)
    writer.run(ORG, UpdateRepo("api", changes={"has_wiki": False}, expect={}))
    reader.read(ORG)
    assert api.calls_to("repo_settings") == [
        ("repo_settings", ORG, "api"),
        ("repo_settings", ORG, "web"),
        ("repo_settings", ORG, "api"),
    ]


# --- writing ----------------------------------------------------------------------------------


def test_a_repo_is_made_with_its_marks_in_the_call_that_makes_it() -> None:
    api = fake_with()
    ReposWriter(api).run(ORG, CreateRepo(Repo("api", marks=MARKS)))
    assert api.calls_to("create_repo") == [("create_repo", ORG, "api", "private", MARKS.values())]


def test_a_repo_is_made_then_given_its_provider_settings_then_its_topics() -> None:
    api = fake_with()
    wanted = ProviderSettings(has_wiki=False, delete_branch_on_merge=True)
    ReposWriter(api).run(ORG, CreateRepo(Repo("api", topics=("a",), provider=wanted)))
    assert [call[0] for call in api.writes] == ["create_repo", "update_repo", "set_topics"]


def test_a_repo_is_made_with_no_settings_call_where_it_declares_none() -> None:
    api = fake_with()
    ReposWriter(api).run(ORG, CreateRepo(Repo("api")))
    assert [call[0] for call in api.writes] == ["create_repo"]


def test_an_update_renames_then_sets_topics_under_the_new_name() -> None:
    api = fake_with(Repo("api"))
    changes = {"name": "platform-api", "visibility": "private", "topics": ("a",)}
    ReposWriter(api).run(ORG, UpdateRepo("api", changes=changes, expect={}))
    assert api.writes == [
        ("update_repo", ORG, "api", {"name": "platform-api", "visibility": "private"}),
        ("set_topics", ORG, "platform-api", ("a",)),
    ]


def test_an_update_sets_provider_settings_with_the_repos_own_in_one_call() -> None:
    api = fake_with(Repo("api"))
    changes = {"visibility": "public", "has_wiki": False, "allow_squash_merge": True}
    ReposWriter(api).run(ORG, UpdateRepo("api", changes=changes, expect={}))
    assert api.writes == [("update_repo", ORG, "api", changes)]


def test_an_archive_marks_the_repo_before_archiving_it() -> None:
    api = fake_with(Repo("api", marks=MARKS))
    ReposWriter(api).run(ORG, ArchiveRepo("api", REMOVED, expect={}))
    assert api.writes == [
        ("set_properties", ORG, "api", REMOVED.values()),
        ("update_repo", ORG, "api", {"archived": True}),
    ]


def test_a_restore_unarchives_the_repo() -> None:
    api = fake_with(Repo("api", archived=True, marks=REMOVED))
    ReposWriter(api).run(ORG, RestoreRepo("api", expect={}))
    assert api.writes == [("update_repo", ORG, "api", {"archived": False})]


def test_marking_a_repo_anew_sets_its_properties() -> None:
    api = fake_with(Repo("api"))
    ReposWriter(api).run(ORG, SetMarks("api", MARKS, expect={}))
    assert api.writes == [("set_properties", ORG, "api", MARKS.values())]


def test_a_write_github_refuses_is_refused_naming_the_repo() -> None:
    api = fake_with(Repo("api", archived=True))
    api.fail(bad_gateway(), on=["update_repo"])
    with pytest.raises(WriteRefused, match="repo api in acme: GitHub answered 502"):
        ReposWriter(api).run(ORG, RestoreRepo("api", expect={}))


# --- a repo that's busy -----------------------------------------------------------------------

STILL_CHANGING = (
    "Failed to update visibility. A previous repository operation is still in progress."
)


@pytest.mark.parametrize(
    "busy", [unprocessable(STILL_CHANGING), conflict()], ids=["in progress", "409"]
)
def test_a_write_to_a_repo_github_is_still_changing_is_tried_again_until_it_is_made(
    busy: ApiError,
) -> None:
    api, clock = fake_with(Repo("api", archived=True)), Clock()
    api.fail(busy, on=["update_repo"], times=2)
    writer_over(api, clock).run(ORG, RestoreRepo("api", expect={}))
    assert ReposReader(api, PLACING).read(ORG)["name:api"].archived is False


def test_a_busy_repo_is_waited_for_between_tries() -> None:
    api, clock = fake_with(Repo("api", archived=True)), Clock()
    api.fail(conflict(), on=["update_repo"], times=2)
    writer_over(api, clock).run(ORG, RestoreRepo("api", expect={}))
    assert len(clock.waits) == 2


def test_a_repo_still_busy_after_the_wait_is_refused() -> None:
    api, clock = fake_with(Repo("api", archived=True)), Clock()
    api.fail(conflict(), on=["update_repo"])
    with pytest.raises(WriteRefused, match="409"):
        writer_over(api, clock).run(ORG, RestoreRepo("api", expect={}))
    assert clock.now == BUSY_FOR


def test_any_other_refusal_is_refused_at_once() -> None:
    api, clock = fake_with(Repo("api", archived=True)), Clock()
    api.fail(unprocessable("Validation Failed: name already exists"), on=["update_repo"])
    with pytest.raises(WriteRefused, match="already exists"):
        writer_over(api, clock).run(ORG, RestoreRepo("api", expect={}))
    assert clock.waits == []
