"""What a declared repo's pairing tells whoever reads the plan: a claim, or a new repo where one it
could be under another name isn't declared any more."""

from dataclasses import replace

import pytest
from tests.support.repo import MARKS, TREE_ID, repo

from treepos.core.codes import Code
from treepos.framework.notice import Notice
from treepos.github.repository.marks import Marks
from treepos.github.repository.notice import notice
from treepos.github.repository.owner import ORG, RepoOwner

DECLARED = repo(marks=MARKS, previously=("old-api",))


def test_the_trees_own_repo_says_nothing() -> None:
    assert notice(DECLARED, repo("old-api", id=9, marks=MARKS, read_by=TREE_ID), ()) == ()


@pytest.mark.parametrize(
    "marks",
    [None, Marks("99", ORG, "api"), replace(MARKS, status="removed")],
    ids=["unmarked", "another tree's", "removed"],
)
def test_a_repo_the_tree_doesnt_manage_is_a_claim(marks: Marks | None) -> None:
    live = repo(id=9, marks=marks, read_by=TREE_ID)
    assert notice(DECLARED, live, ()) == (Notice(Code.REPO_CLAIMED, {"name": "api"}),)


@pytest.mark.parametrize(
    ("marks", "told"),
    [
        (replace(MARKS, handle="old"), True),
        (replace(MARKS, owner=RepoOwner(7)), True),
        (replace(MARKS, owner=RepoOwner(7), handle="old"), False),
        (replace(MARKS, status="removed"), False),
        (None, False),
    ],
    ids=["its owner's", "its handle's", "neither's", "one removed already", "unmarked"],
)
def test_a_new_repo_names_one_nobody_declares_now_that_it_could_be(
    marks: Marks | None, told: bool
) -> None:
    unwanted = [repo("web", id=9, marks=marks, read_by=TREE_ID)]
    expected = (Notice(Code.REPO_REPLACED, {"old": "web", "new": "api"}),) if told else ()
    assert notice(DECLARED, None, unwanted) == expected
