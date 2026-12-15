"""Whether a tree manages a live repo, as its marks say."""

from dataclasses import replace

import pytest
from tests.support.repo import MARKS, RUN, repo

from treepos.github.repository.model import managed
from treepos.github.values.marks import REMOVED


@pytest.mark.parametrize(
    ("marks", "managed_here"),
    [
        (MARKS, True),
        (replace(MARKS, status=REMOVED), False),
        (replace(MARKS, tree="2"), False),
        (None, False),
    ],
    ids=["its marks", "removed", "another tree's", "unmarked"],
)
def test_a_run_manages_a_repo_its_trees_marks_name_managed(
    marks: object, managed_here: bool
) -> None:
    assert managed(repo(marks=marks), RUN) is managed_here
