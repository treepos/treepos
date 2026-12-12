"""A set in config: written as a list, read as a tuple, and a repeat is dropped."""

import pytest
from pydantic import TypeAdapter, ValidationError

from treepos.framework.sets import Set
from treepos.framework.spec import Spec


class Tagged(Spec):
    tags: Set[str] = ()


def test_a_set_reads_as_a_tuple_in_the_order_written() -> None:
    assert Tagged.model_validate({"tags": ["b", "a"]}).tags == ("b", "a")


def test_a_value_written_again_is_dropped_keeping_the_first() -> None:
    assert Tagged.model_validate({"tags": ["a", "b", "a"]}).tags == ("a", "b")


def test_its_items_stay_strict() -> None:
    with pytest.raises(ValidationError, match="valid string"):
        Tagged.model_validate({"tags": [1]})


def test_its_schema_lets_a_value_be_written_again() -> None:
    assert "uniqueItems" not in TypeAdapter[tuple[str, ...]](Set[str]).json_schema()
