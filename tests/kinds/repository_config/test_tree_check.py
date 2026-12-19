"""A repository config's rule that treepos sets: `internal` visibility isn't supported yet."""

import pytest
from tests.support.stub_kinds import kinds
from tests.support.walk import built, written

from treepos.framework.tree import TreeContext
from treepos.kinds.repository_config import REPOSITORY_CONFIG
from treepos.kinds.repository_config.tree_check import tree_check

KINDS = kinds(REPOSITORY_CONFIG)


@pytest.mark.parametrize(
    ("visibility", "problems"),
    [("private", []), ("internal", ["spec.github.visibility"])],
)
def test_internal_visibility_is_refused_as_not_supported_yet(
    visibility: str, problems: list[str]
) -> None:
    config, _ = built(written("repository_config", "api", github={"visibility": visibility}), KINDS)
    assert config is not None
    assert [str(p.at) for p in tree_check(config, TreeContext(tree=config))] == problems
