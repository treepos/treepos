"""A repository config's `internal` visibility, which only an enterprise's orgs have."""

from tests.support.walk import built, written

from treepos.framework.tree import TreeContext
from treepos.kinds.repository_config.tree_check import tree_check


def test_internal_visibility_is_refused_as_no_org_is_in_an_enterprise_yet() -> None:
    for visibility, problems in (("private", []), ("internal", ["spec.github.visibility"])):
        config, _ = built(written("repository_config", "api", github={"visibility": visibility}))
        assert config is not None
        assert [str(p.at) for p in tree_check(config, TreeContext(tree=config))] == problems
