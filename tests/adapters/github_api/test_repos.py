"""Repos over GitHub's API: the reader and writer, run over a fake of the client protocol, against
the repos contract and for what's particular to GitHub's API."""

from collections.abc import Iterable
from typing import cast

import pytest
from tests.contracts.repos import (
    DEFINED,
    HANDLE,
    ORG,
    OWNER,
    VALUES,
    ReposContract,
    created,
    tree_manages,
)
from tests.support.api_errors import bad_gateway, retried, unprocessable
from tests.support.fake_github_api.repos import FakeReposApi
from tests.support.fake_github_api.shared import SharedFake
from tests.support.github_data import string_properties

from treepos.adapters.github_api.repos import AloneReads, ReposReader, ReposWriter
from treepos.github.repository.model import Repo
from treepos.github.repository.operations import (
    ArchiveRepo,
    CreateRepo,
    RepoOperation,
    RestoreRepo,
    UpdateRepo,
)
from treepos.github.repository.provider import ProviderSettings
from treepos.github.repository.repo_id import RepoId
from treepos.ports.github import Reader, ReadError, Writer, WriteRefused


def fake_with(*repos: Repo, defined: Iterable[str] = DEFINED) -> FakeReposApi:
    api = FakeReposApi(SharedFake(ORG))
    api.shared.github.seed_repos(ORG, repos)
    api.shared.github.properties(ORG).update(string_properties(*defined))
    return api


class TestApiRepos(ReposContract):
    def make(
        self, repos: Iterable[Repo], *, defined: Iterable[str] = DEFINED
    ) -> tuple[Reader[Repo], Writer[RepoOperation]]:
        api, alone = fake_with(*repos, defined=defined), AloneReads()  # shared, as a run's are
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


def test_a_repos_custom_property_values_are_read_as_they_are() -> None:
    api = fake_with(Repo("api"))
    api.values_of(ORG, "api", {**VALUES, "teams": ("a", "b")})
    assert ReposReader(api, tree_manages).read(ORG)["api"].properties == {
        **VALUES,
        "teams": ("a", "b"),
    }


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
        Repo("api", properties=VALUES, provider=ProviderSettings(allow_squash_merge=False)),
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
    api = fake_with(
        Repo("api", properties=VALUES), Repo("web", properties={**VALUES, HANDLE: "web"})
    )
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


def test_a_repo_is_made_with_its_property_values_in_the_call_that_makes_it() -> None:
    api = fake_with()
    ReposWriter(api).run(ORG, CreateRepo(Repo("api"), VALUES))
    assert api.shared.calls_to("create_repo") == [("create_repo", ORG, "api", "private", VALUES)]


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


def test_an_archive_sets_the_repos_property_values_before_archiving_it() -> None:
    api = fake_with(Repo("api", properties=VALUES))
    ReposWriter(api).run(ORG, ArchiveRepo("api", {HANDLE: "web"}, expect={}))
    assert api.shared.writes == [
        ("set_properties", ORG, "api", {HANDLE: "web"}),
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

API = Repo("api", properties=VALUES)


def test_a_create_tried_again_and_then_refused_is_done_where_the_repo_reads_back_with_them() -> (
    None
):
    api = fake_with(API)  # GitHub made it before its answer was lost
    api.shared.fail(retried(422), on=["create_repo"])
    ReposWriter(api).run(ORG, created(API))


def test_a_repo_found_made_gives_its_id_to_the_repos_it_owns() -> None:
    api = fake_with(API)
    api.shared.fail(retried(422), on=["create_repo"], times=1)
    writer = ReposWriter(api)
    writer.run(ORG, created(API))
    writer.run(ORG, CreateRepo(Repo("web"), {OWNER: RepoId("api"), HANDLE: "web"}))
    sent = cast("dict[str, str]", api.shared.calls_to("create_repo")[-1][-1])
    assert sent[OWNER] == str({r.name: r.id for r in api.repos(ORG)}["api"])


@pytest.mark.parametrize(
    "there",
    [
        Repo("api", properties={**VALUES, OWNER: "7"}),
        Repo("api", properties={**VALUES, HANDLE: "web"}),
        Repo("api"),
    ],
    ids=["another owner's", "another handle's", "with none"],
)
def test_a_create_tried_again_and_then_refused_is_refused_where_the_repo_there_isnt_it(
    there: Repo,
) -> None:
    api = fake_with(there)
    api.shared.fail(retried(422), on=["create_repo"])
    with pytest.raises(WriteRefused, match="422"):
        ReposWriter(api).run(ORG, created(API))


def test_a_create_tried_again_is_refused_where_github_gives_the_repo_without_properties() -> None:
    api = fake_with(API)
    api.lists_repo_as(ORG, "api", properties=None)
    api.shared.fail(retried(422), on=["create_repo"])
    with pytest.raises(WriteRefused, match="422"):
        ReposWriter(api).run(ORG, created(API))


def test_a_create_tried_again_and_then_refused_is_refused_where_no_repo_is_there() -> None:
    api = fake_with()
    api.shared.fail(retried(502), on=["create_repo"])
    with pytest.raises(WriteRefused, match="502"):
        ReposWriter(api).run(ORG, created(API))


def test_a_create_with_no_values_tried_again_is_refused_as_it_cant_be_told_from_anyones() -> None:
    api = fake_with(Repo("api"))
    api.shared.fail(retried(422), on=["create_repo"])
    with pytest.raises(WriteRefused, match="422"):
        ReposWriter(api).run(ORG, CreateRepo(Repo("api")))


def test_a_create_refused_without_being_tried_again_is_refused_whatever_reads() -> None:
    api = fake_with(API)
    api.shared.fail(unprocessable("Validation Failed: name already exists"), on=["create_repo"])
    with pytest.raises(WriteRefused, match="already exists"):
        ReposWriter(api).run(ORG, created(API))


def test_a_repo_isnt_made_naming_a_repo_this_run_didnt_make() -> None:
    api = fake_with(API)  # there already, but whose ID nobody has told it
    with pytest.raises(WriteRefused, match="repo api wasn't made by this run"):
        ReposWriter(api).run(ORG, CreateRepo(Repo("web"), {OWNER: RepoId("api"), HANDLE: "web"}))
    assert list(ReposReader(api, tree_manages).read(ORG)) == ["api"]
