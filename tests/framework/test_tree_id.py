"""A tree's ID: lowercase letters, digits and single hyphens, at most 58, such as a UUID."""

import pytest
from pydantic import TypeAdapter, ValidationError
from tests.support.json_schema import schema_takes

from treepos.framework.tree_id import TreeId

TREE_ID = TypeAdapter[str](TreeId)


@pytest.mark.parametrize(
    "text", ["4f1c2e9a-0b7d-4e7a-9c2e-1d3b5a6f8e21", "812044", "acme", "a" * 58]
)
def test_a_uuid_or_any_handle_like_name_is_a_tree_id(text: str) -> None:
    assert TREE_ID.validate_python(text) == text
    assert schema_takes(TREE_ID, text)


@pytest.mark.parametrize("text", ["", "Acme", "a--b", "-a", "a b", "a" * 59])
def test_anything_else_isnt(text: str) -> None:
    with pytest.raises(ValidationError, match="isn't a tree ID"):
        TREE_ID.validate_python(text)
    assert not schema_takes(TREE_ID, text)
