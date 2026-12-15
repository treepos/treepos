"""Whether a live repo is managed, as its marks say."""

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
        (None, False),
    ],
    ids=["its marks", "removed", "unmarked"],
)
def test_a_repo_is_managed_where_its_marks_say_managed(marks: object, managed_here: bool) -> None:
    assert managed(repo(marks=marks), RUN) is managed_here
