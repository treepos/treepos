"""What a declared repo's pairing tells whoever reads the plan: a claim, or a new repo where one it
could be under another name isn't declared any more."""

from dataclasses import replace

import pytest
from tests.support.repo import MARKS, RUN, repo

from treepos.core.codes import Code
from treepos.framework.notice import Notice
from treepos.github.repository.marks import Marks
from treepos.github.repository.notice import notice
from treepos.github.repository.owner import ORG, RepoOwner
from treepos.github.values.marks import REMOVED

DECLARED = repo(marks=MARKS)


def test_the_trees_own_repo_says_nothing() -> None:
    assert notice(DECLARED, repo("old-api", id=9, marks=MARKS), (), RUN) == ()


@pytest.mark.parametrize(
    "marks",
    [None, Marks("99", ORG, "api"), replace(MARKS, status=REMOVED)],
    ids=["unmarked", "another tree's", "removed"],
)
def test_a_repo_the_tree_doesnt_manage_is_a_claim(marks: Marks | None) -> None:
    live = repo(id=9, marks=marks)
    assert notice(DECLARED, live, (), RUN) == (Notice(Code.REPO_CLAIMED, {"name": "api"}),)


@pytest.mark.parametrize(
    ("marks", "told"),
    [
        (replace(MARKS, handle="old"), True),
        (replace(MARKS, owner=RepoOwner(7)), True),
        (replace(MARKS, owner=RepoOwner(7), handle="old"), False),
        (replace(MARKS, status=REMOVED), False),
        (None, False),
    ],
    ids=["its owner's", "its handle's", "neither's", "one removed already", "unmarked"],
)
def test_a_new_repo_names_one_nobody_declares_now_that_it_could_be(
    marks: Marks | None, told: bool
) -> None:
    unwanted = [repo("web", id=9, marks=marks)]
    expected = (Notice(Code.REPO_REPLACED, {"old": "web", "new": "api"}),) if told else ()
    assert notice(DECLARED, None, unwanted, RUN) == expected
