"""Repos over GitHub's API: the reader and writer, run over a fake of the client protocol, against
the repos contract and for what's particular to GitHub's API."""

from collections.abc import Iterable
from typing import cast

import pytest
from tests.contracts.repos import MARKS, ORG, REMOVED, ReposContract, tree_manages
from tests.support.api_errors import bad_gateway, retried, unprocessable
from tests.support.fake_github_api.repos import FakeReposApi
from tests.support.fake_github_api.shared import SharedFake

from treepos.adapters.github_api.repos import AloneReads, ReposReader, ReposWriter
from treepos.github.repository.marks import Marks
from treepos.github.repository.model import Repo
from treepos.github.repository.operations import (
    ArchiveRepo,
    CreateRepo,
    RepoOperation,
    RestoreRepo,
    UpdateRepo,
)
from treepos.github.repository.owner import OrgOwner, PendingOwner, RepoOwner
from treepos.github.repository.provider import ProviderSettings
from treepos.github.values.marks import PROPERTIES
from treepos.ports.github import Reader, ReadError, Writer, WriteRefused


def fake_with(*repos: Repo, marked: bool = True) -> FakeReposApi:
    api = FakeReposApi(SharedFake(ORG))
    api.shared.github.seed_repos(ORG, repos)
    if marked:
        api.shared.github.properties(ORG).update(PROPERTIES)
    return api


class TestApiRepos(ReposContract):
    def make(
        self, repos: Iterable[Repo], *, marked: bool = True
    ) -> tuple[Reader[Repo], Writer[RepoOperation]]:
        api, alone = fake_with(*repos, marked=marked), AloneReads()  # shared, as a run's are
        return ReposReader(api, tree_manages, alone), ReposWriter(api, alone=alone)


# --- reading ----------------------------------------------------------------------------------


def test_a_repo_github_lists_with_no_description_is_read_with_an_empty_one() -> None:
    api = fake_with(Repo("api"))
    assert ReposReader(api, tree_manages).read(ORG)["api"].provider.description == ""


def test_a_visibility_treepos_doesnt_know_is_a_read_error() -> None:
    api = fake_with(Repo("api"))
    api.lists_repo_as(ORG, "api", visibility="secret")
    with pytest.raises(ReadError, match="visibility"):
        ReposReader(api, tree_manages).read(ORG)


@pytest.mark.parametrize(
    "values",
    [
        {"treepos_owner": "1"},
        MARKS.values() | {"treepos_marks": "2"},
        MARKS.values() | {"treepos_status": "lost"},
    ],
    ids=["some marks only", "another format", "a status it can't read"],
)
def test_marks_that_cant_be_read_are_a_read_error_never_unmarked(values: dict[str, str]) -> None:
    api = fake_with(Repo("api"))
    api.values_of(ORG, "api", values)
    with pytest.raises(ReadError, match="marks can't be read"):
        ReposReader(api, tree_manages).read(ORG)


def test_a_mark_holding_several_values_cant_be_read() -> None:
    api = fake_with(Repo("api"))
    api.values_of(ORG, "api", {**MARKS.values(), "treepos_status": ("managed",)})
    with pytest.raises(ReadError, match="treepos_status hold several values"):
        ReposReader(api, tree_manages).read(ORG)


def test_a_repo_that_still_has_an_old_trees_mark_is_read_by_the_four_marks_it_has_now() -> None:
    api = fake_with(Repo("api"))
    api.values_of(ORG, "api", MARKS.values() | {"treepos_tree": "812044"})
    assert ReposReader(api, tree_manages).read(ORG)["api"].marks == MARKS


def test_a_repo_with_only_an_old_trees_mark_is_unmarked() -> None:
    api = fake_with(Repo("api"))
    api.values_of(ORG, "api", {"treepos_tree": "812044"})
    assert ReposReader(api, tree_manages).read(ORG)["api"].marks is None


def test_other_properties_are_no_marks() -> None:
    api = fake_with(Repo("api"))
    api.values_of(ORG, "api", {"team": "platform"})
    assert ReposReader(api, tree_manages).read(ORG)["api"].marks is None


def test_a_listing_that_fails_is_a_read_error() -> None:
    api = fake_with()
    api.shared.fail(bad_gateway())
    with pytest.raises(ReadError, match="502"):
        ReposReader(api, tree_manages).read(ORG)


def test_a_setting_value_treepos_doesnt_know_is_a_read_error_never_unset() -> None:
    api = fake_with(Repo("api"))
    api.lists_repo_as(ORG, "api", settings={"has_wiki": "sometimes"})
    with pytest.raises(ReadError, match="api"):
        ReposReader(api, tree_manages).read(ORG)


# --- what a read costs ------------------------------------------------------------------------


def trees_and_others_repos() -> FakeReposApi:
    return fake_with(
        Repo("api", marks=MARKS, provider=ProviderSettings(allow_squash_merge=False)),
        Repo("web", provider=ProviderSettings(allow_squash_merge=False)),
    )


def test_a_repo_the_tree_manages_is_read_with_the_settings_only_reading_it_alone_holds() -> None:
    live = ReposReader(trees_and_others_repos(), tree_manages).read(ORG)
    assert live["api"].provider.allow_squash_merge is False


def test_a_repo_the_tree_doesnt_manage_is_read_without_them() -> None:
    live = ReposReader(trees_and_others_repos(), tree_manages).read(ORG)
    assert live["web"].provider.allow_squash_merge is None


def test_only_the_repos_the_tree_manages_are_read_alone() -> None:
    api = trees_and_others_repos()
    ReposReader(api, tree_manages).read(ORG)
    assert api.shared.calls_to("repo") == [("repo", ORG, "api")]


def test_a_repo_read_alone_is_read_once_until_treepos_writes_it() -> None:
    web = Marks(OrgOwner(), "web")
    api = fake_with(Repo("api", marks=MARKS), Repo("web", marks=web))
    alone = AloneReads()
    reader, writer = ReposReader(api, tree_manages, alone), ReposWriter(api, alone=alone)
    reader.read(ORG)
    reader.read(ORG)
    writer.run(ORG, UpdateRepo("api", changes={"has_wiki": False}, expect={}))
    reader.read(ORG)
    assert api.shared.calls_to("repo") == [
        ("repo", ORG, "api"),
        ("repo", ORG, "web"),
        ("repo", ORG, "api"),
    ]


# --- writing ----------------------------------------------------------------------------------


def test_a_repo_is_made_with_its_marks_in_the_call_that_makes_it() -> None:
    api = fake_with()
    ReposWriter(api).run(ORG, CreateRepo(Repo("api", marks=MARKS)))
    assert api.shared.calls_to("create_repo") == [
        ("create_repo", ORG, "api", "private", MARKS.values())
    ]


def test_a_repo_is_made_then_given_its_provider_settings_then_its_topics() -> None:
    api = fake_with()
    wanted = ProviderSettings(has_wiki=False, delete_branch_on_merge=True)
    ReposWriter(api).run(ORG, CreateRepo(Repo("api", topics=("a",), provider=wanted)))
    assert [call[0] for call in api.shared.writes] == ["create_repo", "update_repo", "set_topics"]


def test_a_repo_is_made_with_no_settings_call_where_it_declares_none() -> None:
    api = fake_with()
    ReposWriter(api).run(ORG, CreateRepo(Repo("api")))
    assert [call[0] for call in api.shared.writes] == ["create_repo"]


def test_an_update_renames_then_sets_topics_under_the_new_name() -> None:
    api = fake_with(Repo("api"))
    changes = {"name": "platform-api", "visibility": "private", "topics": ("a",)}
    ReposWriter(api).run(ORG, UpdateRepo("api", changes=changes, expect={}))
    assert api.shared.writes == [
        ("update_repo", ORG, "api", {"name": "platform-api", "visibility": "private"}),
        ("set_topics", ORG, "platform-api", ("a",)),
    ]


def test_an_archive_marks_the_repo_before_archiving_it() -> None:
    api = fake_with(Repo("api", marks=MARKS))
    ReposWriter(api).run(ORG, ArchiveRepo("api", REMOVED, expect={}))
    assert api.shared.writes == [
        ("set_properties", ORG, "api", REMOVED.values()),
        ("update_repo", ORG, "api", {"archived": True}),
    ]


def test_a_write_github_refuses_is_refused_naming_the_repo() -> None:
    api = fake_with(Repo("api", archived=True))
    api.shared.fail(bad_gateway(), on=["update_repo"])
    with pytest.raises(WriteRefused, match="repo api in acme: GitHub answered 502"):
        ReposWriter(api).run(ORG, RestoreRepo("api", expect={}))


# --- a write tried again ------------------------------------------------------------------------

RENAME = UpdateRepo("api", changes={"name": "platform-api"}, expect={})


def test_a_rename_tried_again_and_then_refused_is_done_where_the_new_name_reads() -> None:
    api = fake_with(Repo("platform-api"))  # GitHub renamed it before answering 5xx
    api.shared.fail(retried(422), on=["update_repo"])
    ReposWriter(api).run(ORG, RENAME)


def test_a_rename_tried_again_and_then_refused_is_refused_where_the_new_name_doesnt_read() -> None:
    api = fake_with(Repo("api"))
    api.shared.fail(retried(502), on=["update_repo"])
    with pytest.raises(WriteRefused, match="502"):
        ReposWriter(api).run(ORG, RENAME)


def test_a_rename_tried_again_and_then_refused_is_refused_where_only_the_old_case_reads() -> None:
    api = fake_with(Repo("api"))
    api.shared.fail(retried(502), on=["update_repo"])
    with pytest.raises(WriteRefused, match="502"):
        ReposWriter(api).run(ORG, UpdateRepo("api", changes={"name": "API"}, expect={}))


def test_a_rename_refused_without_being_tried_again_is_refused_whatever_reads() -> None:
    api = fake_with(Repo("platform-api"))
    api.shared.fail(unprocessable("Validation Failed: name already exists"), on=["update_repo"])
    with pytest.raises(WriteRefused, match="already exists"):
        ReposWriter(api).run(ORG, RENAME)


# --- a create tried again -----------------------------------------------------------------------

API = Repo("api", marks=MARKS)


def test_a_create_tried_again_and_then_refused_is_done_where_the_repo_reads_back_marked() -> None:
    api = fake_with(API)  # GitHub made it before its answer was lost
    api.shared.fail(retried(422), on=["create_repo"])
    ReposWriter(api).run(ORG, CreateRepo(API))


def test_a_repo_found_made_gives_its_id_to_the_repos_it_owns() -> None:
    api = fake_with(API)
    api.shared.fail(retried(422), on=["create_repo"], times=1)
    writer = ReposWriter(api)
    writer.run(ORG, CreateRepo(API))
    writer.run(ORG, CreateRepo(Repo("web", marks=Marks(PendingOwner("api"), "web"))))
    sent = cast("dict[str, str]", api.shared.calls_to("create_repo")[-1][-1])
    assert sent["treepos_owner"] == str({r.name: r.id for r in api.repos(ORG)}["api"])


@pytest.mark.parametrize(
    "there",
    [
        Repo("api", marks=Marks(RepoOwner(7), "api")),
        Repo("api", marks=REMOVED),
        Repo("api"),
    ],
    ids=["another owner's", "removed", "unmarked"],
)
def test_a_create_tried_again_and_then_refused_is_refused_where_the_repo_there_isnt_it(
    there: Repo,
) -> None:
    api = fake_with(there)
    api.shared.fail(retried(422), on=["create_repo"])
    with pytest.raises(WriteRefused, match="422"):
        ReposWriter(api).run(ORG, CreateRepo(API))


def test_a_create_tried_again_is_refused_where_github_gives_the_repo_without_properties() -> None:
    api = fake_with(API)
    api.lists_repo_as(ORG, "api", properties=None)
    api.shared.fail(retried(422), on=["create_repo"])
    with pytest.raises(WriteRefused, match="422"):
        ReposWriter(api).run(ORG, CreateRepo(API))


def test_a_create_tried_again_and_then_refused_is_refused_where_no_repo_is_there() -> None:
    api = fake_with()
    api.shared.fail(retried(502), on=["create_repo"])
    with pytest.raises(WriteRefused, match="502"):
        ReposWriter(api).run(ORG, CreateRepo(API))


def test_an_unmarked_create_tried_again_is_refused_as_there_is_no_telling_it_was_this_one() -> None:
    api = fake_with(Repo("api"))
    api.shared.fail(retried(422), on=["create_repo"])
    with pytest.raises(WriteRefused, match="422"):
        ReposWriter(api).run(ORG, CreateRepo(Repo("api")))


def test_a_create_refused_without_being_tried_again_is_refused_whatever_reads() -> None:
    api = fake_with(API)
    api.shared.fail(unprocessable("Validation Failed: name already exists"), on=["create_repo"])
    with pytest.raises(WriteRefused, match="already exists"):
        ReposWriter(api).run(ORG, CreateRepo(API))


def test_a_repo_isnt_made_for_an_owner_this_run_didnt_make() -> None:
    api = fake_with(Repo("api", marks=MARKS))  # there already, but whose ID nobody has told it
    with pytest.raises(WriteRefused, match="repo api, wasn't made by this run"):
        ReposWriter(api).run(ORG, CreateRepo(Repo("web", marks=Marks(PendingOwner("api"), "web"))))
    assert list(ReposReader(api, tree_manages).read(ORG)) == ["api"]
