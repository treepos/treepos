"""A check of a rule's `validate`: a path, the keywords its value must satisfy, and `when`."""

from typing import Any

import pytest
from pydantic import ValidationError

from treepos.framework.sets import READ_ONCE
from treepos.kinds.policy.check import Check


def check(**fields: Any) -> Check:
    return Check.model_validate({"path": "github.visibility"} | fields)


def test_each_keyword_reads_as_written() -> None:
    written = check(
        const="internal",
        glob=["platform-*"],
        includes=["main"],
        when=[{"path": "github.archived", "const": False}],
    )
    assert (written.const, written.glob, written.includes) == (
        "internal",
        ("platform-*",),
        ("main",),
    )
    assert written.when[0].const is False
    assert check(**{"in": ["private", "internal"]}).in_ == ("private", "internal")
    assert (check(min=1, max=3.5).min, check(min=1, max=3.5).max) == (1, 3.5)


def test_keywords_are_written_together_however_they_combine() -> None:
    both = check(const="internal", **{"in": ["internal", "private"]})
    assert (both.const, both.in_) == ("internal", ("internal", "private"))
    assert (check(min=3, max=1).min, check(min=3, max=1).max) == (3, 1)


REFUSED: list[tuple[dict[str, Any], str]] = [
    ({}, "has no keyword, one of const, in, glob, min, max, includes"),
    ({"in": []}, "at least 1 item"),
    ({"glob": ["*-x"]}, "isn't a name pattern"),
    ({"min": True}, "is a number, not true or false"),
    ({"const": [1]}, "is text, a number or true or false, not a list"),
    ({"const": 1, "when": [{"path": "b", "const": 1, "when": []}]}, "when.0.when"),
    ({"path": "github..name", "const": 1}, "isn't a field path"),
]


@pytest.mark.parametrize(
    ("fields", "says"),
    REFUSED,
    ids=[
        "no keyword",
        "an empty in",
        "a glob",
        "a boolean as a number",
        "a list as a value",
        "a when in a when",
        "a path",
    ],
)
def test_a_check_research_refuses_is_refused_saying_why(fields: dict[str, Any], says: str) -> None:
    with pytest.raises(ValidationError, match=says):
        check(**fields)


def test_each_list_of_values_is_a_set_compared_by_type() -> None:
    written = {"path": "a", "in": [1, True, 1], "glob": ["x*", "x*"], "includes": ["m", "m"]}
    read = Check.model_validate(written, context=READ_ONCE)
    assert (read.in_, read.glob, read.includes) == ((1, True), ("x*",), ("m",))


def test_a_repeat_read_outside_config_is_a_problem_and_an_empty_list_still_refused() -> None:
    with pytest.raises(ValidationError, match="'x' written again"):
        check(**{"in": ["x", "x"]})
    with pytest.raises(ValidationError, match="at least 1 item"):
        check(**{"in": []})


@pytest.mark.parametrize(
    ("fields", "refused"),
    [
        ({"path": "github.*", "const": 1}, "names many fields"),
        ({"const": 1, "when": [{"path": "github[]", "const": 1}]}, "can't step into"),
    ],
)
def test_a_check_reads_one_value_and_a_when_reads_it_whole(
    fields: dict[str, Any], refused: str
) -> None:
    with pytest.raises(ValidationError, match=refused):
        check(**fields)


def test_some_holds_conditions_on_one_element_each_with_a_path_from_it() -> None:
    written = check(
        path="checks", some=[{"path": "context", "const": "ci/test"}, {"path": "ids[]", "min": 1}]
    )
    assert written.some is not None
    assert [(c.path, c.const, c.min) for c in written.some] == [
        ("context", "ci/test", None),
        ("ids[]", None, 1),
    ]


@pytest.mark.parametrize(
    "fields",
    [
        {"some": []},
        {"some": [{"path": "a", "some": [{"path": "b", "const": 1}]}]},
        {"some": [{"path": "a", "when": [{"path": "b", "const": 1}]}]},
    ],
    ids=["no condition", "a some in a some", "a when in a some"],
)
def test_some_takes_conditions_without_some_or_when(fields: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        check(**fields)
