"""Node and field paths."""

import pytest

from treepos.core.paths import FieldPath, NodePath


def test_a_node_path_is_its_handles_joined_by_slashes() -> None:
    assert str(NodePath(("acme", "platform", "data"))) == "acme/platform/data"
    assert NodePath(("acme",)).child("platform") == NodePath(("acme", "platform"))


def test_a_node_is_above_those_below_it_and_not_itself_or_its_siblings() -> None:
    acme, platform = NodePath(("acme",)), NodePath(("acme", "platform"))
    assert acme.is_above(platform)
    assert acme.is_above(platform.child("data"))
    assert not acme.is_above(acme)
    assert not platform.is_above(acme)
    assert not platform.is_above(NodePath(("acme", "platform-data")))


@pytest.mark.parametrize("sibling", ["apps", "web"], ids=["before it", "after it"])
def test_a_node_isnt_above_a_siblings_children_whichever_way_their_handles_sort(
    sibling: str,
) -> None:
    assert not NodePath(("acme", "platform")).is_above(NodePath(("acme", sibling, "data")))


def test_a_field_path_reads_as_it_is_written() -> None:
    assert str(FieldPath(("spec", "repositories", 0, "handle"))) == "spec.repositories[0].handle"
    assert str(FieldPath(("spec",)) / FieldPath(("github", "name"))) == "spec.github.name"
    assert str(FieldPath()) == ""


def test_a_field_path_is_a_json_pointer_with_its_keys_escaped() -> None:
    assert FieldPath(("spec", "repositories", 0, "handle")).pointer == "/spec/repositories/0/handle"
    assert FieldPath(("a/b", "c~d")).pointer == "/a~1b/c~0d"
    assert FieldPath().pointer == ""


def test_a_fields_parent_is_the_path_without_its_last_part() -> None:
    assert FieldPath(("spec", "name")).parent == FieldPath(("spec",))
    assert FieldPath(("spec", "github", "name")).parent == FieldPath(("spec", "github"))
    assert FieldPath().parent is None
