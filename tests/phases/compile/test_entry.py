"""The node a ref's file is the input of: the child node's, when every kind its field holds is a
node kind; otherwise the node of the file the ref is in."""

from treepos.core.paths import NodePath
from treepos.framework.catalogue import Catalogue
from treepos.framework.holds import Holds
from treepos.framework.kind import Kind, Role
from treepos.framework.spec import Spec
from treepos.phases.compile.entry import entry_node

CATALOGUE = Catalogue.build(
    [
        Kind(name="realm", role=Role.OBJECT, spec=Spec, node=True),
        Kind(name="widget", role=Role.OBJECT, spec=Spec),
    ]
)
ACME = NodePath(("acme",))
FILES = NodePath(("files",))  # the node of the file the ref is in


def entry(holds: Holds) -> NodePath:
    return entry_node(CATALOGUE, holds, "platform", within=ACME, otherwise=FILES)


def test_a_field_holding_only_node_kinds_makes_the_file_the_child_nodes_entry() -> None:
    assert entry(Holds("realm")) == NodePath(("acme", "platform"))


def test_a_field_holding_any_other_kind_leaves_the_file_with_the_refs() -> None:
    assert entry(Holds("widget")) == FILES
    assert entry(Holds("realm", "widget")) == FILES


def test_a_kind_the_catalogue_doesnt_hold_is_no_node_kind() -> None:
    assert entry(Holds("realm", "unknown")) == FILES
