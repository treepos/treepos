"""An org's repos placed for the tree that reads them, and what can't be placed."""

import pytest

from treepos.github.repository.marks import Marks
from treepos.github.repository.model import Placing, Repo
from treepos.github.repository.placed import Unplaceable, placed

TREE = Placing("1", "1")
MARKS = Marks("1", "1", "api")


def test_each_repo_is_placed_by_its_address_for_the_tree() -> None:
    found = placed([Repo("api", marks=MARKS), Repo("Web")], TREE)
    assert set(found) == {"1/api", "name:web"}
    assert all(repo.placing == TREE for repo in found.values())


def test_two_repos_the_tree_marks_as_one_cant_be_placed() -> None:
    with pytest.raises(Unplaceable, match="both marked 1/api"):
        placed([Repo("api", marks=MARKS), Repo("api-2", marks=MARKS)], TREE)


def test_repos_read_for_no_tree_cant_be_placed_but_none_are_none() -> None:
    assert placed([], None) == {}
    with pytest.raises(Unplaceable, match="runner repo isn't named"):
        placed([Repo("api")], None)
