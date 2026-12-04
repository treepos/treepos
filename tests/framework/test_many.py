"""A list in config, held as a tuple, and a field taking one value or a list of them."""

import pytest
from pydantic import TypeAdapter, ValidationError
from tests.support.json_schema import schema_takes

from treepos.framework.many import Many, OneOrMany
from treepos.framework.spec import Spec


class Tagged(Spec):
    tags: Many[str] = ()


def test_a_list_in_config_is_held_as_a_tuple() -> None:
    assert Tagged.model_validate({"tags": ["a", "b"]}).tags == ("a", "b")
    assert Tagged().tags == ()


def test_its_items_stay_strict() -> None:
    with pytest.raises(ValidationError, match="valid string"):
        Tagged.model_validate({"tags": [22]})


def test_a_field_taking_one_or_many_holds_a_tuple_either_way() -> None:
    adapter = TypeAdapter[tuple[str, ...]](OneOrMany[str])
    assert (adapter.validate_python("a"), adapter.validate_python(["a", "b"])) == (
        ("a",),
        ("a", "b"),
    )
    assert Optional.model_validate({}).tags is None
    assert Optional.model_validate({"tags": None}).tags is None


def test_its_schema_takes_one_value_or_a_list_too() -> None:
    adapter = TypeAdapter[tuple[str, ...]](OneOrMany[str])
    assert (schema_takes(adapter, "a"), schema_takes(adapter, ["a", "b"])) == (True, True)
    assert not schema_takes(adapter, 1)


class Optional(Spec):
    tags: OneOrMany[str] | None = None
