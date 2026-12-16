"""A repo's marks written as GitHub's custom property values."""

from dataclasses import replace

import pytest
from tests.support.repo import MARKS, VALUES

from treepos.github.repository.marks import marks_of
from treepos.github.repository.owner import PendingOwner, RepoOwner
from treepos.github.repository.property_values import values_of
from treepos.github.repository.repo_id import RepoId
from treepos.github.values.marks import OWNER


def test_marks_are_written_as_their_properties_and_read_back() -> None:
    assert values_of(MARKS) == VALUES
    assert marks_of({k: str(v) for k, v in values_of(MARKS).items()}) == MARKS


def test_a_repo_with_no_marks_has_no_values() -> None:
    assert values_of(None) == {}


def test_an_owner_that_is_a_repo_is_its_id_with_the_name_the_plan_tells() -> None:
    named = replace(MARKS, owner=RepoOwner(7, "data"))
    assert values_of(named) == VALUES | {OWNER: RepoId("data", 7)}


def test_an_owner_that_is_a_repo_not_named_is_its_id() -> None:
    assert values_of(replace(MARKS, owner=RepoOwner(7))) == VALUES | {OWNER: "7"}


def test_an_owner_the_plan_makes_is_its_name_with_no_id() -> None:
    assert values_of(replace(MARKS, owner=PendingOwner("data"))) == VALUES | {OWNER: RepoId("data")}


def test_marks_whose_owner_isnt_worked_out_cant_be_written() -> None:
    with pytest.raises(ValueError, match="repo api's owner isn't worked out yet"):
        values_of(replace(MARKS, owner=None))
