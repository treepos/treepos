"""A tree's placing: its ID, and its org's node ID, the top node's."""

from treepos.core.paths import NodePath
from treepos.framework.identity import Identity
from treepos.github.repository.model import Placing
from treepos.github.repository.placing import placing


def test_a_trees_repos_are_placed_by_its_id_in_its_top_orgs_node() -> None:
    assert placing(Identity.of(812044, NodePath(("acme",)))) == Placing("812044", "812044")
