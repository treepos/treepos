"""A tree's identity: its runner repo's ID, the top node's ID, and each node's below it."""

import pytest

from treepos.core.paths import NodePath
from treepos.framework.identity import Identity

ACME = NodePath(("acme",))
IDENTITY = Identity("812044", ACME)


def test_the_top_nodes_id_is_the_runner_repos_and_each_below_adds_its_handle() -> None:
    assert IDENTITY.node_id(ACME) == "812044"
    assert IDENTITY.node_id(ACME.child("platform").child("ml")) == "812044/platform/ml"


def test_a_tree_is_named_by_its_runner_repos_id_which_tells_that_repo_apart() -> None:
    identity = Identity.of(812044, ACME)
    assert identity == IDENTITY
    assert identity.is_runner_repo(812044)
    assert not identity.is_runner_repo(9)
    assert not identity.is_runner_repo(None)


def test_a_node_outside_the_top_has_no_id_in_the_tree() -> None:
    with pytest.raises(ValueError, match="isn't at or below the top"):
        IDENTITY.node_id(NodePath(("other",)))
