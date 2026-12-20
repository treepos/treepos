"""Plain scalars, resolved by YAML 1.2's core schema."""

import pytest
from tests.support.as_json import as_json

from treepos.adapters.renderer_none.scalars import NotJSON, resolve_plain
from treepos.core.json import JSON


@pytest.mark.parametrize(
    ("text", "value"),
    [
        ("", None),
        ("~", None),
        ("null", None),
        ("true", True),
        ("False", False),
        ("22", 22),
        ("-7", -7),
        ("0755", 755),  # a decimal in YAML 1.2, never octal
        ("0o17", 15),
        ("0x1F", 31),
        ("1.10", 1.1),
        ("6.02e23", 6.02e23),
    ],
)
def test_the_core_schema_resolves_nulls_booleans_and_numbers(text: str, value: JSON) -> None:
    assert as_json(resolve_plain(text)) == as_json(value)


@pytest.mark.parametrize("text", ["no", "yes", "on", "off", "y", "2027-11-10", "1.2.3", "v1"])
def test_what_yaml_1_1_would_have_read_differently_stays_a_string(text: str) -> None:
    assert resolve_plain(text) == text


@pytest.mark.parametrize("text", [".inf", "-.Inf", ".nan", "1e999", "-1e999", "9" * 5000])
def test_a_number_json_cant_hold_is_refused(text: str) -> None:
    with pytest.raises(NotJSON):
        resolve_plain(text)
