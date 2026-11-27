"""`runner` 0.1: only `top` so far, and every setting not built yet refused."""

import pytest
from tests.support.walk import built, written

from treepos.catalogue import CATALOGUE


@pytest.mark.parametrize(
    "field", ["provider", "credential", "renderers", "ref_depth", "checks", "unmanaged"]
)
def test_a_setting_not_built_yet_is_refused_never_ignored(field: str) -> None:
    _, findings = built(written("runner", "acme-runner", top={}, **{field: {}}))
    assert any("isn't a field of runner" in finding for finding in findings)


def test_the_runner_is_no_node_so_its_top_is_the_trees_root() -> None:
    assert not CATALOGUE.is_node("runner")
