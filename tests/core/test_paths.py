"""Node and field paths."""

from treepos.core.paths import FieldPath, NodePath


def test_a_node_path_is_its_handles_joined_by_slashes() -> None:
    assert str(NodePath(("acme", "platform", "data"))) == "acme/platform/data"
    assert NodePath(("acme",)).child("platform") == NodePath(("acme", "platform"))


def test_a_field_path_reads_as_it_is_written() -> None:
    assert str(FieldPath(("spec", "repositories", 0, "handle"))) == "spec.repositories[0].handle"
    assert str(FieldPath(("spec",)) / FieldPath(("github", "name"))) == "spec.github.name"
    assert str(FieldPath()) == ""
