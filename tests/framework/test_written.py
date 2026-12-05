"""What a value written in config is, in a config's words."""

import datetime

import pytest

from treepos.framework.written import any_of, written_as


@pytest.mark.parametrize(
    ("value", "says"),
    [
        (True, "true or false"),
        (3, "a whole number"),
        (1.5, "a decimal number"),
        ("x", "text"),
        ({"a": 1}, "a mapping"),
        ([1], "a list"),
        (datetime.date(2026, 1, 1), "a date"),
        (object(), "something else"),
    ],
    ids=repr,
)
def test_a_value_is_named_as_config_writes_it(value: object, says: str) -> None:
    assert written_as(value) == says


@pytest.mark.parametrize(
    ("holds", "says"),
    [(("text",), "text"), (("text", "a list"), "text or a list"), (("a", "b", "c"), "a, b or c")],
    ids=repr,
)
def test_what_a_field_holds_is_any_of_its_things_as_one(holds: tuple[str, ...], says: str) -> None:
    assert any_of(*holds) == says
