"""A set in config: written as a list, read as a tuple, and a repeat read once as config."""

import pytest
from pydantic import TypeAdapter, ValidationError

from treepos.framework.sets import READ_ONCE, OneOrSet, Set
from treepos.framework.spec import Spec


class Tagged(Spec):
    tags: Set[str] = ()
    mixed: Set[int | float | bool] = ()
    either: OneOrSet[str] = ()
    maybe: OneOrSet[str] | None = None


def test_a_set_reads_as_a_tuple_in_the_order_written() -> None:
    assert Tagged.model_validate({"tags": ["b", "a"]}).tags == ("b", "a")


def test_read_as_config_a_value_written_again_is_read_once_keeping_the_first() -> None:
    assert Tagged.model_validate({"tags": ["a", "b", "a"]}, context=READ_ONCE).tags == ("a", "b")


def test_read_otherwise_a_value_written_again_is_a_problem_naming_each() -> None:
    with pytest.raises(ValidationError, match="'a', 'b' written again") as raised:
        Tagged.model_validate({"tags": ["a", "b", "a", "b", "a"]})
    assert [e["type"] for e in raised.value.errors()] == ["written_again"]


def test_its_items_stay_strict() -> None:
    with pytest.raises(ValidationError, match="valid string"):
        Tagged.model_validate({"tags": [1]})


def test_its_schema_lets_a_value_be_written_again() -> None:
    assert "uniqueItems" not in TypeAdapter[tuple[str, ...]](Set[str]).json_schema()


def test_values_are_compared_by_type_so_one_and_true_are_two() -> None:
    written = {"mixed": [1, True, 1]}
    assert Tagged.model_validate(written, context=READ_ONCE).mixed == (1, True)
    with pytest.raises(ValidationError) as raised:
        Tagged.model_validate(written)
    [repeat] = raised.value.errors()
    assert repeat.get("ctx") == {"values": "1"}  # true is no repeat of 1


def test_a_one_or_many_set_takes_one_value_or_a_list_held_once() -> None:
    assert Tagged.model_validate({"either": "a"}).either == ("a",)
    assert Tagged.model_validate({"either": ["a", "b", "a"]}, context=READ_ONCE).either == (
        "a",
        "b",
    )
    with pytest.raises(ValidationError, match="'a' written again"):
        Tagged.model_validate({"either": ["a", "a"]})


def test_a_one_or_many_set_may_be_left_out_or_none() -> None:
    assert Tagged.model_validate({}).maybe is None
    assert Tagged.model_validate({"maybe": None}).maybe is None


def test_a_one_or_many_sets_schema_takes_one_value_or_a_list() -> None:
    one = {"type": "string"}
    schema = TypeAdapter[tuple[str, ...]](OneOrSet[str]).json_schema()
    assert schema == {"anyOf": [one, {"type": "array", "items": one}]}


def test_a_whole_number_and_a_decimal_are_two_values() -> None:
    assert Tagged.model_validate({"mixed": [1, 1.0]}).mixed == (1, 1.0)
