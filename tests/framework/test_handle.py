"""A handle: lowercase letters, digits and single hyphens, at most 64 characters."""

import pytest
from pydantic import TypeAdapter, ValidationError

from treepos.framework.handle import Handle

HANDLE = TypeAdapter(Handle)


@pytest.mark.parametrize("handle", ["acme", "platform-api", "a1", "x" * 64])
def test_a_handle_is_lowercase_letters_digits_and_single_hyphens(handle: str) -> None:
    assert HANDLE.validate_python(handle) == handle


@pytest.mark.parametrize("handle", ["", "Acme", "a--b", "-a", "a-", "a_b", "a.b", "x" * 65])
def test_anything_else_is_refused_saying_what_a_handle_is(handle: str) -> None:
    with pytest.raises(
        ValidationError, match="lowercase letters, digits and single hyphens, at most 64"
    ):
        HANDLE.validate_python(handle)
