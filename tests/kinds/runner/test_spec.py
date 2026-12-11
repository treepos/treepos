"""`runner`: `top` and the credential so far, and every setting not built yet refused."""

import pytest
from tests.support.walk import built, built_codes, written

from treepos.catalogue import CATALOGUE
from treepos.core.codes import Code


@pytest.mark.parametrize("field", ["provider", "renderers", "ref_depth", "checks", "unmanaged"])
def test_a_setting_not_built_yet_is_refused_never_ignored(field: str) -> None:
    runner = written("runner", "acme-runner", tree="812044", top={}, **{field: {}})
    assert (f"spec.{field}", Code.UNKNOWN_FIELD) in built_codes(runner)


@pytest.mark.parametrize(
    ("tree", "says"),
    [({}, "spec.tree: is required"), ({"tree": "Acme_1"}, "'Acme_1' isn't a tree ID")],
    ids=["missing", "not a tree ID"],
)
def test_the_runner_declares_its_trees_id(tree: dict[str, str], says: str) -> None:
    _, findings = built(written("runner", "acme-runner", top={}, **tree))
    assert any(says in finding for finding in findings)


def test_the_runner_is_no_node_so_its_top_is_the_trees_root() -> None:
    assert not CATALOGUE.is_node("runner")
