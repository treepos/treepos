"""Removing a repo: archived and marked removed, never deleted, expecting the marks it read."""

from dataclasses import replace

import pytest

from treepos.github.repository.marks import Marks
from treepos.github.repository.model import Placing, Repo
from treepos.github.repository.operations import ArchiveRepo, SetMarks
from treepos.github.repository.removal import remove

TREE = Placing("812044", "812044")
MARKS = Marks("812044", "812044/platform", "api")


def test_a_repo_the_tree_marks_keeps_its_marks_removed() -> None:
    repo = Repo("api", id=9, marks=MARKS, placing=TREE)
    assert remove([repo]) == (
        ArchiveRepo(
            "api", replace(MARKS, status="removed"), {"id": 9, "marks": MARKS, "archived": False}
        ),
    )


@pytest.mark.parametrize(
    "marks", [None, Marks("99", "99", "web")], ids=["unmarked", "another tree's"]
)
def test_a_repo_the_tree_never_marked_is_marked_as_its_own_under_its_orgs_node(
    marks: Marks | None,
) -> None:
    repo = Repo("web", id=12, marks=marks, placing=TREE)
    assert remove([repo]) == (
        ArchiveRepo(
            "web",
            Marks("812044", "812044", "repo-12", "removed"),
            {"id": 12, "marks": marks, "archived": False},
        ),
    )


def test_an_archived_repo_is_only_marked_and_one_already_removed_is_left_alone() -> None:
    archived = Repo("web", archived=True, id=12, placing=TREE)
    removed = Repo("api", archived=True, id=9, marks=replace(MARKS, status="removed"), placing=TREE)
    assert remove([archived, removed]) == (
        SetMarks("web", Marks("812044", "812044", "repo-12", "removed"), {"id": 12, "marks": None}),
    )


def test_a_repo_no_tree_read_is_a_bug() -> None:
    with pytest.raises(ValueError, match="removed by no tree"):
        remove([Repo("web", id=12)])
