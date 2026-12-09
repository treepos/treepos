"""The repos a writer made, whose IDs the marks of those they own name them by."""

from dataclasses import replace

import pytest
from tests.support.repo import MARKS

from treepos.github.repository.made import Made
from treepos.ports.github import WriteRefused

OWNED = replace(MARKS, owner=None, owner_name="data")


def test_marks_whose_owner_was_made_name_it_by_the_id_it_was_given() -> None:
    made = Made()
    made.add("acme", "Data", 7)
    assert made.owned("acme", OWNED) == replace(MARKS, owner="7")


def test_marks_that_name_their_owner_already_are_as_they_were() -> None:
    assert Made().owned("acme", MARKS) == MARKS


def test_an_owner_made_in_another_org_or_not_at_all_is_refused() -> None:
    made = Made()
    made.add("other", "data", 7)
    with pytest.raises(WriteRefused, match="repo data, wasn't made by this run"):
        made.owned("acme", OWNED)
