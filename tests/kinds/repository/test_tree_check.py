"""A repository's config has the repo's own handle."""

import pytest
from tests.support.stub_kinds import kinds
from tests.support.walk import built_ok, written

from treepos.framework.tree import TreeContext
from treepos.kinds.repository import REPOSITORY
from treepos.kinds.repository.tree_check import tree_check

KINDS = kinds(REPOSITORY)


@pytest.mark.parametrize(
    ("handle", "problems"),
    [("api", []), ("other", ["spec.config"])],
    ids=["its repo's", "another"],
)
def test_a_config_with_another_handle_than_its_repos_is_refused(
    handle: str, problems: list[str]
) -> None:
    config = written("repository_config", handle)
    repo = built_ok(written("repository", "api", github={"name": "api"}, config=config), KINDS)
    assert [str(p.at) for p in tree_check(repo, TreeContext(tree=repo))] == problems
