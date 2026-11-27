"""A repo's marks, as GitHub's custom property values, and read back from them."""

import pytest

from treepos.github.repository.marks import Marks, UnreadableMarks, marks_of

MARKS = Marks(tree="812044", node="812044/platform", handle="api")


def test_marks_are_written_as_their_properties_and_read_back() -> None:
    values = MARKS.values()
    assert values == {
        "treepos_tree": "812044",
        "treepos_node": "812044/platform",
        "treepos_handle": "api",
        "treepos_status": "managed",
        "treepos_marks": "1",
    }
    assert marks_of(values) == MARKS


def test_a_repo_with_none_of_the_marks_is_marked_by_no_tree() -> None:
    assert marks_of({}) is None
    assert marks_of({"team": "platform"}) is None


@pytest.mark.parametrize(
    "values",
    [
        MARKS.values() | {"treepos_marks": "2"},
        {k: v for k, v in MARKS.values().items() if k != "treepos_handle"},
        MARKS.values() | {"treepos_status": "lost"},
        {"treepos_tree": "812044"},
    ],
    ids=["another format", "a value missing", "a status it can't read", "some marks only"],
)
def test_marks_that_are_there_but_cant_be_read_are_unreadable_never_absent(
    values: dict[str, str],
) -> None:
    with pytest.raises(UnreadableMarks):
        marks_of(values)
