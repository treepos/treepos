"""A repo's diff: a create, a claim, a restore, a rename, a replacement or a change."""

from dataclasses import replace

from treepos.github.repository.diff import diff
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

TREE = Placing("812044", "812044")
MARKS = Marks("812044", "812044", "api")
DECLARED = Repo("api", "public", ("config",), marks=MARKS, previously=("old-api",), placing=TREE)
LIVE = Repo("api", "public", ("config",), id=9, marks=MARKS, placing=TREE)


def test_a_repo_that_isnt_there_is_made_with_its_settings_and_marks() -> None:
    assert diff(DECLARED, None) == (CreateRepo(Repo("api", "public", ("config",), marks=MARKS)),)


def test_a_repo_as_declared_changes_nothing() -> None:
    assert diff(DECLARED, LIVE) == ()


def test_a_claim_marks_the_repo_then_sets_what_differs() -> None:
    live = replace(LIVE, visibility="private", marks=None)
    assert diff(DECLARED, live) == (
        SetMarks("api", MARKS, expect={"id": 9, "marks": None}),
        UpdateRepo(
            "api",
            changes={"visibility": "public"},
            expect={"id": 9, "name": "api", "visibility": "private", "topics": ("config",)},
        ),
    )


def test_a_removed_repo_declared_again_is_marked_managed_and_unarchived() -> None:
    removed = replace(MARKS, status="removed")
    live = replace(LIVE, archived=True, marks=removed)
    assert diff(DECLARED, live) == (
        SetMarks("api", MARKS, expect={"id": 9, "marks": removed}),
        RestoreRepo("api", expect={"id": 9, "archived": True}),
    )


def test_a_repo_under_a_former_name_or_another_case_is_renamed_in_place() -> None:
    for name in ("old-api", "API"):
        (update,) = diff(DECLARED, replace(LIVE, name=name))
        assert update == UpdateRepo(
            name,
            changes={"name": "api"},
            expect={"id": 9, "name": name, "visibility": "public", "topics": ("config",)},
        )


def test_the_marked_repo_under_a_name_not_listed_is_archived_and_a_new_one_made() -> None:
    live = replace(LIVE, name="elsewhere")
    removed = replace(MARKS, status="removed")
    made = CreateRepo(Repo("api", "public", ("config",), marks=MARKS))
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
        UpdateRepo(
            "api",
            changes={"has_wiki": False},
            expect={
                "id": 9,
                "name": "api",
                "visibility": "public",
                "topics": ("config",),
                "has_wiki": True,
            },
        ),
    )


def test_a_provider_setting_left_out_is_left_as_github_has_it() -> None:
    assert diff(DECLARED, replace(LIVE, provider=ProviderSettings(has_wiki=True))) == ()


def test_a_provider_setting_not_read_is_set_expecting_nothing_of_it() -> None:
    declared = replace(DECLARED, provider=ProviderSettings(allow_squash_merge=False))
    (update,) = diff(declared, LIVE)
    assert update == UpdateRepo(
        "api",
        changes={"allow_squash_merge": False},
        expect={"id": 9, "name": "api", "visibility": "public", "topics": ("config",)},
    )


def test_a_repo_is_made_with_its_provider_settings() -> None:
    declared = replace(DECLARED, provider=ProviderSettings(has_wiki=False))
    (made,) = diff(declared, None)
    assert made == CreateRepo(
        Repo("api", "public", ("config",), marks=MARKS, provider=ProviderSettings(has_wiki=False))
    )


def test_a_commit_message_is_set_with_its_title_as_github_takes_them() -> None:
    wanted = ProviderSettings(merge_commit_title="PR_TITLE", merge_commit_message="PR_BODY")
    seen = ProviderSettings(merge_commit_title="PR_TITLE", merge_commit_message="BLANK")
    (update,) = diff(replace(DECLARED, provider=wanted), replace(LIVE, provider=seen))
    assert isinstance(update, UpdateRepo)
    assert update.changes == {"merge_commit_message": "PR_BODY", "merge_commit_title": "PR_TITLE"}
    assert update.expect["merge_commit_title"] == "PR_TITLE"
