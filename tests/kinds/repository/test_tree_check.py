"""A repository's config has the repo's own handle."""

from tests.support.walk import built, written

from treepos.framework.tree import TreeContext
from treepos.kinds.repository.tree_check import tree_check


def test_a_config_with_another_handle_than_its_repos_is_refused() -> None:
    for handle, problems in (("api", []), ("other", ["spec.config"])):
        config = written("repository_config", handle)
        repo, findings = built(written("repository", "api", github={"name": "api"}, config=config))
        assert findings == []
        assert repo is not None
        assert [str(p.at) for p in tree_check(repo, TreeContext(tree=repo))] == problems


def test_a_config_declaring_its_own_repo_is_refused_as_it_would_act_on_its_existence() -> None:
    itself = written("repository", "again", github={"name": "API"})
    config = written("repository_config", "api", repositories=[itself])
    repo, _ = built(written("repository", "api", github={"name": "api"}, config=config))
    assert repo is not None
    assert [str(p.at) for p in tree_check(repo, TreeContext(tree=repo))] == [
        "spec.config.spec.repositories[0]"
    ]
