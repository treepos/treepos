"""An org's repos placed for the tree that reads them, and what can't be placed."""

import pytest
from tests.support.repo import MARKS, TREE, repo

from treepos.github.repository.placed import Unplaceable, placed


def test_each_repo_is_placed_by_its_address_for_the_tree() -> None:
    found = placed([repo("api", marks=MARKS), repo("Web")], TREE)
    assert set(found) == {"812044/api", "name:web"}
    assert all(repo.placing == TREE for repo in found.values())


def test_two_repos_the_tree_marks_as_one_cant_be_placed() -> None:
    with pytest.raises(Unplaceable, match="both marked 812044/api"):
        placed([repo("api", marks=MARKS), repo("api-2", marks=MARKS)], TREE)
