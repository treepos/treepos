"""A policy's rule: what it matches, makes writable, and checks, requires or denies."""

from typing import Any

import pytest
from pydantic import ValidationError

from treepos.kinds.policy.rule import Rule


def rule(**fields: Any) -> Rule:
    return Rule.model_validate({"handle": "teams", "match": {"kind": "team"}} | fields)


def test_writable_takes_every_field_a_field_and_one_taken_out() -> None:
    assert rule(writable=["*", "github.*", "github.name", "!github.privacy"]).writable == (
        "*",
        "github.*",
        "github.name",
        "!github.privacy",
    )


def test_by_default_a_rule_makes_nothing_writable_and_requires_and_denies_nothing() -> None:
    written = rule()
    assert (written.writable, written.validate_, written.required, written.deny) == (
        (),
        (),
        False,
        False,
    )
    assert written.distinct is None


@pytest.mark.parametrize("entry", ["!", "!github..name", "github.na-me", "!*.x"])
def test_a_writable_entry_that_isnt_a_field_path_is_refused(entry: str) -> None:
    with pytest.raises(ValidationError, match="isn't a field path"):
        rule(writable=[entry])


def test_distinct_counts_at_most_its_max_of_values_at_a_path() -> None:
    written = rule(distinct={"path": "github.access.collaborators[].id", "max": 3})
    assert written.distinct is not None
    assert (written.distinct.path, written.distinct.max) == ("github.access.collaborators[].id", 3)
    with pytest.raises(ValidationError, match="greater than or equal to 0"):
        rule(distinct={"path": "a", "max": -1})


def test_a_rule_that_denies_what_it_matches_neither_validates_nor_requires_it() -> None:
    with pytest.raises(ValidationError, match="denies what it matches, so validates nothing"):
        rule(deny=True, validate=[{"path": "a", "const": 1}])
    with pytest.raises(ValidationError, match="denies what it matches, so can't require it"):
        rule(deny=True, required=True)
