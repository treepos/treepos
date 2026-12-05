"""A tree's identity: the ID its runner object declares, the top node's, and each node's below,
named by a fixed-length hash of its handles so it fits in a mark at any depth."""

import base64
import hashlib

import pytest

from treepos.core.paths import NodePath
from treepos.framework.identity import Identity

ACME = NodePath(("acme",))
IDENTITY = Identity("812044", ACME)


def hashed(*handles: str) -> str:
    """The hash the design gives: SHA-256 of the handles joined by `/`, its first 16 characters in
    lowercase base32.

    An independent restatement of the design, not a call of the code under test, so a change to
    how the code hashes fails the test that expects the design's value."""
    digest = hashlib.sha256("/".join(handles).encode()).digest()
    return base64.b32encode(digest).decode().lower()[:16]


def test_the_top_nodes_id_is_the_trees() -> None:
    assert IDENTITY.node_id(ACME) == "812044"


def test_a_node_below_is_the_trees_id_and_a_hash_of_its_handles_from_the_top() -> None:
    assert (
        IDENTITY.node_id(ACME.child("platform").child("ml")) == f"812044/{hashed('platform', 'ml')}"
    )


def test_each_path_has_its_own_id_and_the_same_path_always_the_same() -> None:
    ids = {IDENTITY.node_id(ACME.child(a).child(b)) for a, b in [("a", "bc"), ("ab", "c")]}
    assert len(ids) == 2
    assert IDENTITY.node_id(ACME.child("ml")) == IDENTITY.node_id(ACME.child("ml"))


def test_a_node_any_depth_below_the_longest_tree_id_fits_in_a_mark() -> None:
    deep = ACME
    for _ in range(40):
        deep = deep.child("h" * 64)
    assert len(Identity("t" * 58, ACME).node_id(deep)) == 75


def test_a_node_outside_the_top_has_no_id_in_the_tree() -> None:
    with pytest.raises(ValueError, match="isn't at or below the top"):
        IDENTITY.node_id(NodePath(("other",)))
