"""A repository config's rule that treepos sets: `internal` visibility isn't supported yet."""

import pytest
from tests.support.walk import built, written

from treepos.framework.tree import TreeContext
from treepos.kinds.repository_config.tree_check import tree_check


@pytest.mark.parametrize(
    ("visibility", "problems"),
    [("private", []), ("internal", ["spec.github.visibility"])],
)
def test_internal_visibility_is_refused_as_not_supported_yet(
    visibility: str, problems: list[str]
) -> None:
    config, _ = built(written("repository_config", "api", github={"visibility": visibility}))
    assert config is not None
    assert [str(p.at) for p in tree_check(config, TreeContext(tree=config))] == problems
