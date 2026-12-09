"""Whether a tree manages a live repo, as its marks say."""

from dataclasses import replace

import pytest
from tests.support.repo import MARKS, TREE_ID, repo

from treepos.github.repository.model import managed, managed_by


@pytest.mark.parametrize(
    ("marks", "managed_here"),
    [
        (MARKS, True),
        (replace(MARKS, status="removed"), False),
        (replace(MARKS, tree="2"), False),
        (None, False),
    ],
    ids=["its marks", "removed", "another tree's", "unmarked"],
)
def test_a_tree_manages_a_repo_its_marks_name_it_managed_by(
    marks: object, managed_here: bool
) -> None:
    assert managed_by(repo(marks=marks), TREE_ID) is managed_here


def test_a_live_repo_is_managed_as_the_tree_that_read_it_says() -> None:
    assert managed(repo(marks=MARKS, read_by=TREE_ID))
    assert not managed(repo(marks=MARKS))
