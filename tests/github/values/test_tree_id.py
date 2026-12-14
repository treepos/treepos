"""A tree's ID: lowercase letters, digits and single hyphens, at most 75, such as a UUID."""

import pytest

from treepos.github.values.tree_id import tree_id


@pytest.mark.parametrize(
    "text", ["4f1c2e9a-0b7d-4e7a-9c2e-1d3b5a6f8e21", "812044", "acme", "a" * 75]
)
def test_a_uuid_or_any_handle_like_name_is_a_tree_id(text: str) -> None:
    assert tree_id(text) == text


@pytest.mark.parametrize("text", ["", "Acme", "a--b", "-a", "a b", "a" * 76])
def test_anything_else_isnt(text: str) -> None:
    with pytest.raises(ValueError, match="isn't a tree ID"):
        tree_id(text)
