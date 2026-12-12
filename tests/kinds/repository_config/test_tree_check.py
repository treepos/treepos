"""A repository config's rule that needs the tree: a visibility GitHub lets a repo of the tree's
org have, the org being in no enterprise yet."""

import pytest
from tests.support.walk import built, written

from treepos.framework.tree import TreeContext
from treepos.kinds.repository_config.tree_check import tree_check


@pytest.mark.parametrize(
    ("visibility", "problems"),
    [("private", []), ("internal", ["spec.github.visibility"])],
)
def test_internal_visibility_is_refused_as_no_org_is_in_an_enterprise_yet(
    visibility: str, problems: list[str]
) -> None:
    config, _ = built(written("repository_config", "api", github={"visibility": visibility}))
    assert config is not None
    assert [str(p.at) for p in tree_check(config, TreeContext(tree=config))] == problems
