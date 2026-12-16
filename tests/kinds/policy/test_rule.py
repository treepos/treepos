"""A policy's rule: what it matches, makes writable, and checks, requires or denies."""

from typing import Any

import pytest
from pydantic import ValidationError

from treepos.framework.sets import READ_ONCE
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


def test_a_rule_that_denies_what_it_matches_may_validate_and_require_it_too() -> None:
    written = rule(deny=True, validate=[{"path": "a", "const": 1}], required=True)
    assert (written.deny, len(written.validate_), written.required) == (True, 1, True)


def test_its_writable_entries_are_each_held_once() -> None:
    written = {"handle": "teams", "match": {"kind": "team"}, "writable": ["*", "!a", "*"]}
    assert Rule.model_validate(written, context=READ_ONCE).writable == ("*", "!a")


@pytest.mark.parametrize("entry", ["github.access[]", "!github.access[].id", "!github.*", "!*"])
def test_writable_takes_a_path_in_any_form(entry: str) -> None:
    assert rule(writable=[entry]).writable == (entry,)


def test_a_distinct_path_takes_any_form() -> None:
    assert rule(distinct={"path": "github.*", "max": 1}).distinct is not None


def test_a_default_is_a_path_and_any_value_with_an_optional_when() -> None:
    written = rule(
        defaults=[
            {"path": "github.privacy", "value": "closed"},
            {"path": "github.topics", "value": ["a"], "when": [{"path": "x", "const": 1}]},
        ]
    )
    assert [(d.path, d.value, len(d.when)) for d in written.defaults] == [
        ("github.privacy", "closed", 0),
        ("github.topics", ["a"], 1),
    ]


@pytest.mark.parametrize(
    ("default", "refused"),
    [
        ({"path": "github.*", "value": 1}, "which a default can't fill"),
        ({"path": "*", "value": 1}, "which a default can't fill"),
        ({"path": "github.name"}, "Field required"),
    ],
)
def test_a_default_names_one_path_and_a_value(default: dict[str, Any], refused: str) -> None:
    with pytest.raises(ValidationError, match=refused):
        rule(defaults=[default])


def test_a_default_fills_in_each_element_and_its_when_takes_any_form() -> None:
    default = {"path": "a[].b", "value": 1, "when": [{"path": "c.*", "const": 1}]}
    assert rule(defaults=[default]).defaults[0].path == "a[].b"
