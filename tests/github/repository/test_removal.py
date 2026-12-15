"""Removing a repo: archived and marked removed, never deleted, expecting the marks it read."""

from dataclasses import replace

from tests.support.repo import MARKS, RUN, repo

from treepos.github.repository.marks import Marks
from treepos.github.repository.operations import ArchiveRepo, SetMarks
from treepos.github.repository.owner import ORG, RepoOwner
from treepos.github.repository.removal import remove
from treepos.github.values.marks import REMOVED


def test_a_repo_with_marks_keeps_them_removed() -> None:
    live = repo(id=9, marks=MARKS)
    assert remove([live], RUN) == (
        ArchiveRepo(
            "api", replace(MARKS, status=REMOVED), {"id": 9, "marks": MARKS, "archived": False}
        ),
    )


def test_a_repo_with_no_marks_is_marked_owned_by_its_org() -> None:
    live = repo("web", id=12)
    assert remove([live], RUN) == (
        ArchiveRepo(
            "web", Marks(ORG, "repo-12", REMOVED), {"id": 12, "marks": None, "archived": False}
        ),
    )


def test_a_repo_another_owner_marked_managed_keeps_its_owner_and_handle_removed() -> None:
    theirs = Marks(RepoOwner(7), "web")
    live = repo("web", id=12, marks=theirs)
    assert remove([live], RUN) == (
        ArchiveRepo(
            "web", replace(theirs, status=REMOVED), {"id": 12, "marks": theirs, "archived": False}
        ),
    )


def test_an_archived_repo_is_only_marked_and_one_already_removed_is_left_alone() -> None:
    archived = repo("web", archived=True, id=12)
    removed = repo(archived=True, id=9, marks=replace(MARKS, status=REMOVED))
    assert remove([archived, removed], RUN) == (
        SetMarks("web", Marks(ORG, "repo-12", REMOVED), {"id": 12, "marks": None}),
    )
