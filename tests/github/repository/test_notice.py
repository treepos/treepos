"""What a declared repo's pairing tells whoever reads the plan: a claim, or a replacement."""

from dataclasses import replace

import pytest
from tests.support.repo import MARKS, TREE, repo

from treepos.core.codes import Code
from treepos.framework.notice import Notice
from treepos.github.repository.marks import Marks
from treepos.github.repository.notice import notice

DECLARED = repo(marks=MARKS, previously=("old-api",), placing=TREE)


def test_a_create_or_the_trees_own_repo_says_nothing() -> None:
    assert notice(DECLARED, None) == ()
    assert notice(DECLARED, repo("old-api", id=9, marks=MARKS, placing=TREE)) == ()


@pytest.mark.parametrize(
    "marks",
    [None, Marks("99", "99", "api"), replace(MARKS, status="removed")],
    ids=["unmarked", "another tree's", "removed"],
)
def test_a_repo_the_tree_didnt_mark_is_a_claim(marks: Marks | None) -> None:
    live = repo(id=9, marks=marks, placing=TREE)
    assert notice(DECLARED, live) == (Notice(Code.REPO_CLAIMED, {"name": "api"}),)


def test_the_marked_repo_under_a_name_not_listed_is_a_replacement() -> None:
    live = repo("elsewhere", id=9, marks=MARKS, placing=TREE)
    assert notice(DECLARED, live) == (
        Notice(Code.REPO_REPLACED, {"old": "elsewhere", "new": "api"}),
    )
