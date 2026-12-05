"""A repo's diff: a create, a claim, a restore, a rename, a replacement or a change."""

from dataclasses import replace
from typing import Any

import pytest
from tests.support.repo import MARKS, TREE, repo

from treepos.github.repository.diff import diff
from treepos.github.repository.model import Repo
from treepos.github.repository.operations import (
    ArchiveRepo,
    CreateRepo,
    RestoreRepo,
    SetMarks,
    UpdateRepo,
)
from treepos.github.repository.provider import ProviderSettings
from treepos.github.repository.settings import as_seen


def public(**fields: Any) -> Repo:
    """The repo `api`, public with a topic, marked as the tree marks it, with `fields` over it."""
    return repo(visibility="public", topics=("config",), marks=MARKS, **fields)


DECLARED = public(previously=("old-api",), placing=TREE)
LIVE = public(id=9, placing=TREE)


def test_a_repo_that_isnt_there_is_made_with_its_settings_and_marks() -> None:
    assert diff(DECLARED, None) == (CreateRepo(public()),)


def test_a_repo_as_declared_changes_nothing() -> None:
    assert diff(DECLARED, LIVE) == ()


def test_a_claim_marks_the_repo_then_sets_what_differs() -> None:
    live = replace(LIVE, visibility="private", marks=None)
    assert diff(DECLARED, live) == (
        SetMarks("api", MARKS, expect={"id": 9, "marks": None}),
        UpdateRepo("api", changes={"visibility": "public"}, expect=as_seen(live)),
    )


def test_a_removed_repo_declared_again_is_marked_managed_and_unarchived() -> None:
    removed = replace(MARKS, status="removed")
    live = replace(LIVE, archived=True, marks=removed)
    assert diff(DECLARED, live) == (
        SetMarks("api", MARKS, expect={"id": 9, "marks": removed}),
        RestoreRepo("api", expect={"id": 9, "archived": True}),
    )


@pytest.mark.parametrize("name", ["old-api", "API"], ids=["a former name", "another case"])
def test_a_repo_under_a_former_name_or_another_case_is_renamed_in_place(name: str) -> None:
    live = replace(LIVE, name=name)
    assert diff(DECLARED, live) == (
        UpdateRepo(name, changes={"name": "api"}, expect=as_seen(live)),
    )


def test_the_marked_repo_under_a_name_not_listed_is_archived_and_a_new_one_made() -> None:
    live = replace(LIVE, name="elsewhere")
    removed = replace(MARKS, status="removed")
    made = CreateRepo(public())
    assert diff(DECLARED, live) == (
        ArchiveRepo("elsewhere", removed, {"id": 9, "marks": MARKS, "archived": False}),
        made,
    )
    archived = replace(live, archived=True)
    assert diff(DECLARED, archived) == (
        SetMarks("elsewhere", removed, {"id": 9, "marks": MARKS}),
        made,
    )


def test_a_provider_setting_declared_is_set_when_it_differs_expecting_what_was_read() -> None:
    declared = replace(DECLARED, provider=ProviderSettings(has_wiki=False, has_issues=True))
    live = replace(LIVE, provider=ProviderSettings(has_wiki=True, has_issues=True))
    assert diff(declared, live) == (
        UpdateRepo("api", changes={"has_wiki": False}, expect=as_seen(live) | {"has_wiki": True}),
    )


def test_a_provider_setting_left_out_is_left_as_github_has_it() -> None:
    assert diff(DECLARED, replace(LIVE, provider=ProviderSettings(has_wiki=True))) == ()


def test_a_provider_setting_not_read_is_set_expecting_nothing_of_it() -> None:
    declared = replace(DECLARED, provider=ProviderSettings(allow_squash_merge=False))
    (update,) = diff(declared, LIVE)
    assert update == UpdateRepo("api", changes={"allow_squash_merge": False}, expect=as_seen(LIVE))


def test_a_repo_is_made_with_its_provider_settings() -> None:
    declared = replace(DECLARED, provider=ProviderSettings(has_wiki=False))
    (made,) = diff(declared, None)
    assert made == CreateRepo(public(provider=ProviderSettings(has_wiki=False)))


def test_a_commit_message_is_set_with_its_title_as_github_takes_them() -> None:
    wanted = ProviderSettings(merge_commit_title="PR_TITLE", merge_commit_message="PR_BODY")
    seen = ProviderSettings(merge_commit_title="PR_TITLE", merge_commit_message="BLANK")
    (update,) = diff(replace(DECLARED, provider=wanted), replace(LIVE, provider=seen))
    assert isinstance(update, UpdateRepo)
    assert update.changes == {"merge_commit_message": "PR_BODY", "merge_commit_title": "PR_TITLE"}
    assert update.expect["merge_commit_title"] == "PR_TITLE"
