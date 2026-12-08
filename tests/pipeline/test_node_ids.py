"""Two nodes with one node ID are both errors, as their repos' marks couldn't tell them apart."""

from tests.support.toy_type import toy_type

from treepos.core.codes import Code
from treepos.core.paths import NodePath
from treepos.framework.identity import Identity
from treepos.framework.object_type import ObjectType
from treepos.framework.tree import Wanted
from treepos.pipeline.node_ids import node_ids_clash

ACME = NodePath(("acme",))
DATA, DOCS = ACME.child("data"), ACME.child("docs")
NAMES: ObjectType[str, None] = toy_type("name", lambda name: name, lambda desired, live: ())
WANTED = [
    Wanted(NAMES, name, node) for name, node in zip("abcd", (ACME, DATA, DATA, DOCS), strict=True)
]


class OneHash(Identity):
    """An identity whose hash is the same for every node below the top."""

    def node_id(self, node: NodePath) -> str:
        return self.tree if node == self.top else f"{self.tree}/same"


def test_nodes_with_one_id_are_each_an_error_naming_the_other() -> None:
    found = node_ids_clash(WANTED, OneHash("t", ACME))
    assert [(f.code, f.node, f.params["other"]) for f in found] == [
        (Code.NODE_IDS_CLASH, DATA, "acme/docs"),
        (Code.NODE_IDS_CLASH, DOCS, "acme/data"),
    ]


def test_nodes_with_an_id_each_are_no_error_however_much_each_declares() -> None:
    assert node_ids_clash(WANTED, Identity("t", ACME)) == ()
