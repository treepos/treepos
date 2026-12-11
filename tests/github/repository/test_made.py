"""The repos a writer made, whose IDs the marks of those they own name them by."""

from dataclasses import replace

import pytest
from tests.support.repo import MARKS

from treepos.framework.plan_error import PlanError
from treepos.github.repository.made import OwnerUnknown, owned, read
from treepos.github.repository.owner import PendingOwner, RepoOwner

OWNED = replace(MARKS, owner=PendingOwner("data"))


def test_marks_whose_owner_was_made_name_it_by_the_id_it_was_given_whatever_the_case() -> None:
    pending = replace(MARKS, owner=PendingOwner("Data"))
    assert owned(pending, {"data": 7}) == replace(MARKS, owner=RepoOwner(7))


def test_marks_that_name_their_owner_already_are_as_they_were() -> None:
    assert owned(MARKS, {}) == MARKS


def test_an_owner_not_made_is_refused() -> None:
    with pytest.raises(OwnerUnknown, match="repo data, wasn't made by this run"):
        owned(OWNED, {"web": 7})


def test_marks_whose_owner_isnt_worked_out_are_refused() -> None:
    with pytest.raises(OwnerUnknown, match="owner isn't worked out"):
        owned(replace(MARKS, owner=None), {})


def test_a_plan_naming_a_repo_owner_for_marks_the_org_owns_is_refused() -> None:
    with pytest.raises(PlanError, match="the org owns it, so it names no repo as its owner"):
        read(dict(MARKS.values()), "data", lambda _: MARKS)
