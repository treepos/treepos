"""A list in config, held as a tuple, and a field taking one value or a list of them."""

import pytest
from pydantic import TypeAdapter, ValidationError

from treepos.framework.many import Many, OneOrMany
from treepos.framework.spec import Spec


class Tagged(Spec):
    tags: Many[str] = ()


class MaybeTagged(Spec):
    tags: OneOrMany[str] | None = None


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


def test_a_field_taking_one_or_many_may_be_left_out_or_none() -> None:
    assert MaybeTagged.model_validate({}).tags is None
    assert MaybeTagged.model_validate({"tags": None}).tags is None


def test_its_schema_takes_one_value_or_a_list() -> None:
    one = {"type": "string"}
    schema = TypeAdapter[tuple[str, ...]](OneOrMany[str]).json_schema()
    assert schema == {"anyOf": [one, {"type": "array", "items": one}]}
