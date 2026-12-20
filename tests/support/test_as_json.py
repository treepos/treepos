"""A value written as JSON: types `==` blurs are told apart, and order that doesn't matter isn't."""

from dataclasses import dataclass

import pytest
from pydantic import BaseModel

from tests.support.as_json import as_json


@pytest.mark.parametrize(("one", "other"), [(True, 1), (1, 1.0), (0.0, -0.0), ((1,), (True,))])
def test_values_python_calls_equal_but_of_other_types_are_written_apart(
    one: object, other: object
) -> None:
    assert one == other
    assert as_json(one) != as_json(other)


@dataclass(frozen=True)
class Pair:
    left: object
    right: object


@dataclass(frozen=True)
class Couple:
    left: object
    right: object


def test_a_dataclass_is_its_class_and_its_fields() -> None:
    assert as_json(Pair(1, 2)) == as_json(Pair(1, 2))
    assert as_json(Pair(1, 2)) != as_json(Pair(True, 2))
    assert as_json(Pair(1, 2)) != as_json(Couple(1, 2))


class Flag(BaseModel):
    on: bool | int


class Switch(BaseModel):
    on: bool | int


def test_a_model_is_its_class_and_its_fields() -> None:
    assert as_json(Flag(on=True)) != as_json(Flag(on=1))
    assert as_json(Flag(on=True)) != as_json(Switch(on=True))


def test_a_set_is_written_in_the_order_of_its_elements_json() -> None:
    assert as_json({"b", 2, "a", 10}) == '["a", "b", 10, 2]'


def test_a_value_json_cant_write_is_refused() -> None:
    with pytest.raises(TypeError, match="object has no JSON form here"):
        as_json(object())
