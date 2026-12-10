"""Former names: none is the name now, and each is written once, by the key that compares them."""

import pytest
from pydantic_core import PydanticCustomError

from treepos.framework.former_names import check_former_names


def test_former_names_that_differ_by_the_key_pass() -> None:
    check_former_names("api", ["web", "old"], str.lower)


def test_a_former_name_the_same_as_the_name_now_by_the_key_is_refused() -> None:
    with pytest.raises(ValueError, match="'API' is its name now"):
        check_former_names("api", ["API"], str.lower)


def test_a_former_name_written_twice_by_the_key_is_refused_naming_the_first() -> None:
    with pytest.raises(
        PydanticCustomError, match="'Old' is written twice: it's the same name as 'old'"
    ):
        check_former_names("api", ["old", "Old"], str.lower)
