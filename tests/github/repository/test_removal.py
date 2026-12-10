"""Removing a repo: archived and marked removed, never deleted, expecting the marks it read."""

from dataclasses import replace

import pytest
from tests.support.repo import MARKS, TREE_ID, repo

from treepos.github.repository.marks import Marks
from treepos.github.repository.operations import ArchiveRepo, SetMarks
from treepos.github.repository.owner import ORG
from treepos.github.repository.removal import remove


def test_a_repo_the_tree_marks_keeps_its_marks_removed() -> None:
    live = repo(id=9, marks=MARKS, read_by=TREE_ID)
    assert remove([live]) == (
        ArchiveRepo(
            "api", replace(MARKS, status="removed"), {"id": 9, "marks": MARKS, "archived": False}
        ),
    )


@pytest.mark.parametrize(
    "marks", [None, Marks("99", ORG, "web")], ids=["unmarked", "another tree's"]
)
def test_a_repo_the_tree_never_marked_is_marked_as_its_own_owned_by_its_org(
    marks: Marks | None,
) -> None:
    live = repo("web", id=12, marks=marks, read_by=TREE_ID)
    assert remove([live]) == (
        ArchiveRepo(
            "web",
            Marks("812044", ORG, "repo-12", "removed"),
            {"id": 12, "marks": marks, "archived": False},
        ),
    )


def test_an_archived_repo_is_only_marked_and_one_already_removed_is_left_alone() -> None:
    archived = repo("web", archived=True, id=12, read_by=TREE_ID)
    removed = repo(archived=True, id=9, marks=replace(MARKS, status="removed"), read_by=TREE_ID)
    assert remove([archived, removed]) == (
        SetMarks("web", Marks("812044", ORG, "repo-12", "removed"), {"id": 12, "marks": None}),
    )


def test_a_repo_no_tree_read_is_a_bug() -> None:
    with pytest.raises(ValueError, match="removed by no tree"):
        remove([repo("web", id=12)])
