"""A repo's marks, as GitHub's custom property values, and read back from them."""

from dataclasses import replace

import pytest

from treepos.github.repository.marks import Marks, UnreadableMarks, marks_of
from treepos.github.repository.owner import ORG, PendingOwner, RepoOwner

MARKS = Marks(owner=RepoOwner(812050), handle="api")


def test_marks_are_written_as_their_properties_and_read_back() -> None:
    values = MARKS.values()
    assert values == {
        "treepos_owner": "812050",
        "treepos_handle": "api",
        "treepos_status": "managed",
        "treepos_marks": "1",
    }
    assert marks_of(values) == MARKS


def test_a_repo_the_orgs_own_config_declares_is_owned_by_the_org() -> None:
    assert marks_of(MARKS.values() | {"treepos_owner": "org"}) == replace(MARKS, owner=ORG)


def test_marks_whose_owner_isnt_worked_out_cant_be_written() -> None:
    with pytest.raises(ValueError, match="repo api's owner isn't worked out yet"):
        replace(MARKS, owner=None).values()


def test_marks_whose_owner_isnt_made_yet_cant_be_written() -> None:
    with pytest.raises(ValueError, match="repo data, has no ID until it's made"):
        replace(MARKS, owner=PendingOwner("data")).values()


def test_a_repo_with_none_of_the_marks_is_unmarked() -> None:
    assert marks_of({}) is None
    assert marks_of({"team": "platform"}) is None


def test_the_mark_of_a_tree_an_old_engine_wrote_is_no_mark_and_is_ignored() -> None:
    old = {"treepos_tree": "812044"}
    assert marks_of(old) is None
    assert marks_of(MARKS.values() | old) == MARKS


@pytest.mark.parametrize(
    "values",
    [
        MARKS.values() | {"treepos_marks": "2"},
        {k: v for k, v in MARKS.values().items() if k != "treepos_handle"},
        MARKS.values() | {"treepos_status": "lost"},
        {"treepos_owner": "812050"},
        MARKS.values() | {"treepos_owner": "data"},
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
