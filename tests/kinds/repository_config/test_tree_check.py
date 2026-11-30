"""A repository config's rules that need the tree: `internal` visibility, which only an
enterprise's orgs have, and the repos it declares, which nested repo nodes bring."""

from tests.support.walk import built, written

from treepos.framework.tree import TreeContext
from treepos.kinds.repository_config.tree_check import tree_check


def test_internal_visibility_is_refused_as_no_org_is_in_an_enterprise_yet() -> None:
    for visibility, problems in (("private", []), ("internal", ["spec.github.visibility"])):
        config, _ = built(written("repository_config", "api", github={"visibility": visibility}))
        assert config is not None
        assert [str(p.at) for p in tree_check(config, TreeContext(tree=config))] == problems


def test_a_config_declaring_repos_is_refused_until_nested_repo_nodes_are_built() -> None:
    repo = written("repository", "docs", github={"name": "api-docs"})
    config, _ = built(written("repository_config", "api", repositories=[repo]))
    assert config is not None
    [problem] = tree_check(config, TreeContext(tree=config))
    assert str(problem.at) == "spec.repositories"
    assert "nested repo nodes" in problem.params["problem"]
