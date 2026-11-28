"""A tree's identity: the ID its runner object declares, the top node's, and each node's below."""

import pytest

from treepos.core.paths import NodePath
from treepos.framework.identity import Identity

ACME = NodePath(("acme",))
IDENTITY = Identity("812044", ACME)


def test_the_top_nodes_id_is_the_trees_and_each_below_adds_its_handle() -> None:
    assert IDENTITY.node_id(ACME) == "812044"
    assert IDENTITY.node_id(ACME.child("platform").child("ml")) == "812044/platform/ml"
    uuid = Identity("b74fdcfc-0780-47ed-be40-60a1ca8c2665", ACME)
    assert uuid.node_id(ACME.child("ml")) == "b74fdcfc-0780-47ed-be40-60a1ca8c2665/ml"


def test_a_node_outside_the_top_has_no_id_in_the_tree() -> None:
    with pytest.raises(ValueError, match="isn't at or below the top"):
        IDENTITY.node_id(NodePath(("other",)))
