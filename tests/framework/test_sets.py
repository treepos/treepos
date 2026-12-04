"""A set in config: written as a list, read as a tuple, and a repeat is an error."""

import pytest
from pydantic import TypeAdapter, ValidationError
from tests.support.json_schema import schema_takes

from treepos.framework.sets import Set
from treepos.framework.spec import Spec


class Tagged(Spec):
    tags: Set[str] = ()


def test_a_set_reads_as_a_tuple_in_the_order_written() -> None:
    assert Tagged.model_validate({"tags": ["b", "a"]}).tags == ("b", "a")


def test_a_value_written_twice_is_an_error_naming_it() -> None:
    with pytest.raises(ValidationError, match="'a' is written twice"):
        Tagged.model_validate({"tags": ["a", "b", "a"]})


def test_its_items_stay_strict() -> None:
    with pytest.raises(ValidationError, match="valid string"):
        Tagged.model_validate({"tags": [1]})


def test_its_schema_takes_each_value_once_too() -> None:
    adapter = TypeAdapter[tuple[str, ...]](Set[str])
    assert schema_takes(adapter, ["a", "b"])
    assert not schema_takes(adapter, ["a", "a"])
