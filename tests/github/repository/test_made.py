"""The repos a plan makes, which the values of those they own name."""

from dataclasses import replace

import pytest
from tests.support.repo import MARKS, VALUES
from tests.support.repo_operations import WRITTEN

from treepos.framework.plan_error import PlanError
from treepos.github.repository.made import named, read, waits_for, written
from treepos.github.repository.owner import PendingOwner
from treepos.github.repository.property_values import values_of
from treepos.github.repository.repo_id import RepoId
from treepos.github.values.marks import OWNER

OWNED = values_of(replace(MARKS, owner=PendingOwner("Data")))


def test_values_naming_a_repo_the_plan_makes_wait_for_its_create() -> None:
    assert waits_for(OWNED) == (("repository", "data"),)


def test_values_naming_no_repo_the_plan_makes_wait_for_nothing() -> None:
    assert waits_for(VALUES) == ()
    assert waits_for(VALUES | {OWNER: RepoId("data", 7)}) == ()


def test_a_repo_the_plan_makes_is_written_as_null_and_one_with_an_id_by_it() -> None:
    assert written(OWNED) == WRITTEN | {OWNER: None}
    assert written(VALUES | {OWNER: RepoId("data", 7)}) == WRITTEN | {OWNER: "7"}


def test_the_plan_tells_the_name_of_the_repo_the_values_name() -> None:
    assert named(OWNED) == "Data"
    assert named(VALUES) is None


def test_a_plan_naming_a_repo_owner_for_marks_the_org_owns_is_refused() -> None:
    with pytest.raises(PlanError, match="the org owns it, so it names no repo as its owner"):
        read(dict(WRITTEN), "data", lambda _: MARKS)
