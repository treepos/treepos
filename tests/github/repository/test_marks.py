"""A repo's marks, read from its custom property values."""

import pytest
from tests.support.repo import VALUES

from treepos.github.repository.marks import Marks, UnreadableMarks, marks_of
from treepos.github.repository.owner import ORG, RepoOwner

MARKS = Marks(owner=RepoOwner(812050), handle="api")
HELD = VALUES | {"treepos_owner": "812050"}


def test_marks_are_read_from_their_properties() -> None:
    assert marks_of(HELD) == MARKS


def test_a_repo_the_orgs_own_config_declares_is_owned_by_the_org() -> None:
    assert marks_of(VALUES) == Marks(ORG, "api")


def test_a_repo_with_none_of_the_marks_is_unmarked() -> None:
    assert marks_of({}) is None
    assert marks_of({"team": "platform"}) is None


def test_other_properties_are_read_past_whatever_they_hold() -> None:
    assert marks_of(HELD | {"team": "platform", "teams": ("a", "b")}) == MARKS


def test_the_mark_of_a_tree_an_old_engine_wrote_is_no_mark_and_is_ignored() -> None:
    old = {"treepos_tree": "812044"}
    assert marks_of(old) is None
    assert marks_of(HELD | old) == MARKS


@pytest.mark.parametrize(
    "values",
    [
        HELD | {"treepos_marks": "2"},
        {k: v for k, v in HELD.items() if k != "treepos_handle"},
        HELD | {"treepos_status": "lost"},
        {"treepos_owner": "812050"},
        HELD | {"treepos_owner": "data"},
    ],
    ids=[
        "another format",
        "a value missing",
        "a status it can't read",
        "some marks only",
        "an owner's name",
    ],
)
def test_marks_that_are_there_but_cant_be_read_are_unreadable_never_absent(
    values: dict[str, str],
) -> None:
    with pytest.raises(UnreadableMarks):
        marks_of(values)


def test_a_mark_holding_several_values_is_unreadable() -> None:
    with pytest.raises(UnreadableMarks, match="treepos_status hold several values"):
        marks_of(HELD | {"treepos_status": ("managed",)})
