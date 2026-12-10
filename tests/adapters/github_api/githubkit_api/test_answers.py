"""Reading GitHub's JSON answers: a field of an object, whatever it holds, and a value only where
GitHub gave one of the kind asked for."""

import pytest

from treepos.adapters.github_api.api.errors import ApiError
from treepos.adapters.github_api.githubkit_api.answers import (
    field,
    given,
    id_of,
    object_of,
    strings,
)


def test_a_field_of_an_object_is_whatever_it_holds_and_of_anything_else_none() -> None:
    assert (field({"id": 7}, "id"), id_of({"id": 7}), field([7], "id"), field({}, "id")) == (
        7,
        7,
        None,
        None,
    )


def test_an_answer_that_isnt_an_object_is_an_api_error_saying_what_it_is() -> None:
    assert object_of({"a": 1}, "the repo") == {"a": 1}
    with pytest.raises(ApiError, match="the repo isn't an object"):
        object_of([1], "the repo")


def test_strings_are_a_lists_items_as_text_and_of_anything_else_none() -> None:
    assert (strings(["a", 1]), strings("a")) == (("a", "1"), None)


def test_a_value_is_given_only_where_it_is_of_the_kind_asked_for() -> None:
    assert (given("x", str), given(1, str)) == ("x", None)
