"""A schema problem in a config's words: what a field holds and what was written instead."""

from typing import Any, Literal

import pytest
from pydantic import Field, ValidationError

from treepos.framework.spec import Spec
from treepos.phases.compile.wording import wording


class Part(Spec):
    name: str


class Everything(Spec):
    items: tuple[str, ...] = ()
    labels: dict[str, str] = Field(default_factory=dict)
    part: Part = Part(name="p")
    name: str = "x"
    size: int = 1
    ratio: float = 1.0
    on: bool = False
    level: Literal["none", "read"] = "none"


def said(spec: type[Spec], **written: Any) -> list[str | None]:
    with pytest.raises(ValidationError) as raised:
        spec.model_validate(written)
    return [wording(problem) for problem in raised.value.errors()]


@pytest.mark.parametrize(
    ("written", "says"),
    [
        ({"items": None}, "is a list, and is written empty"),
        ({"items": "a"}, "is a list, not text"),
        ({"labels": ["a"]}, "is a mapping, not a list"),
        ({"part": None}, "is a mapping, and is written empty"),
        ({"name": 3}, "is text, not a whole number"),
        ({"size": "big"}, "is a whole number, not text"),
        ({"size": 1.5}, "is a whole number, not a decimal number"),
        ({"ratio": True}, "is a number, not true or false"),
        ({"on": "yes"}, "is true or false, not text"),
        ({"level": "write"}, "is 'none' or 'read', not 'write'"),
        ({"level": None}, "is 'none' or 'read', and is written empty"),
        ({"level": "w" * 41}, "is 'none' or 'read', not text"),
    ],
    ids=repr,
)
def test_a_field_written_as_something_else_says_what_it_holds_and_what_was_written(
    written: dict[str, Any], says: str
) -> None:
    assert said(Everything, **written) == [says]


def test_a_mapping_says_so_for_each_entry_written_wrong() -> None:
    assert said(Everything, labels={"Bug": 3, "Feature": 3}) == ["is text, not a whole number"] * 2


def test_a_missing_field_is_required() -> None:
    assert said(Part) == ["is required"]


def test_a_problem_with_no_config_wording_is_left_to_its_own() -> None:
    assert said(Part, name="p", other=1) == [None]
