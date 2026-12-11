"""What a runner object holds that a run reads first: the tree's ID, its credential, its top."""

from tests.support.org import organization
from tests.support.repo import TREE_ID
from tests.support.runner import pat, runner
from tests.support.walk import built, built_ok

from treepos.kinds.runner import held


def test_a_runner_holds_its_trees_id_its_credential_and_its_top() -> None:
    tree = built_ok(runner(organization(), credential=pat("bot", "KEY")))
    credential, top = held.credential(tree), held.top(tree)
    assert held.tree_id(tree) == TREE_ID
    assert credential is not None
    assert credential.placed.definition.name == "credential/fine_grained_pat"
    assert top is not None
    assert top.placed.definition.name == "organization"


def test_a_runner_declaring_no_credential_holds_none() -> None:
    assert held.credential(built_ok(runner(organization()))) is None


def test_a_top_that_couldnt_be_built_isnt_held() -> None:
    tree, _ = built(runner({}))
    assert tree is not None
    assert held.top(tree) is None
