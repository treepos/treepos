"""Where a repo is in a tree: by the tree's marks if it's managed, else by its name."""

from dataclasses import replace

from treepos.github.repository.address import address, former
from treepos.github.repository.marks import Marks
from treepos.github.repository.model import Placing, Repo

TREE = Placing("812044", "812044")
API = Repo("API", marks=Marks("812044", "812044", "api"), placing=TREE)


def test_a_repo_the_tree_manages_is_where_its_marks_put_it_whatever_its_name() -> None:
    assert address(API) == address(replace(API, name="renamed")) == "812044/api"


def test_a_repo_with_none_of_the_trees_marks_or_marked_removed_is_under_its_name() -> None:
    assert address(replace(API, marks=None)) == "name:api"
    assert address(replace(API, marks=Marks("99", "99", "api"))) == "name:api"
    assert address(replace(API, marks=Marks("812044", "812044", "api", "removed"))) == "name:api"
    assert address(replace(API, placing=None)) == "name:api"


def test_a_declared_repo_may_claim_one_under_any_of_its_names_as_github_compares_them() -> None:
    assert former(["Platform-API", "api"]) == ("name:platform-api", "name:api")
