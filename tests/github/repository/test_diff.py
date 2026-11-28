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
