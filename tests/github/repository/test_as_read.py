"""A live repo read as the model has it: its marks from its custom property values, and whether
it's managed, as they say."""

from dataclasses import replace

import pytest
from tests.support.repo import MARKS, RUN, VALUES, repo

from treepos.framework.object_type import Unreadable
from treepos.github.repository.as_read import as_read, managed
from treepos.github.values.marks import REMOVED


def test_a_repo_holding_the_marks_values_is_read_with_the_marks() -> None:
    assert as_read(repo(properties=VALUES)).marks == MARKS


def test_a_repo_holding_none_is_read_unmarked() -> None:
    assert as_read(repo(properties={"team": "platform"})).marks is None


def test_the_property_values_are_kept_as_they_were_read() -> None:
    held = VALUES | {"teams": ("a", "b")}
    assert as_read(repo(properties=held)).properties == held


@pytest.mark.parametrize(
    "values",
    [
        {"treepos_owner": "1"},
        VALUES | {"treepos_marks": "2"},
        VALUES | {"treepos_status": "lost"},
        VALUES | {"treepos_status": ("managed",)},
    ],
    ids=["some marks only", "another format", "a status it can't read", "several values"],
)
def test_marks_that_cant_be_read_are_unreadable_never_unmarked_naming_the_repo(
    values: dict[str, str],
) -> None:
    with pytest.raises(Unreadable, match="repo api's marks can't be read"):
        as_read(repo(properties=values))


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
