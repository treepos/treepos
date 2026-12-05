"""The repo a test writes: named, and holding the fields the test gives it."""

from tests.support.repo import MARKS, TREE, repo
from treepos.github.repository.address import address


def test_a_repo_is_api_and_private_unless_a_test_says_otherwise() -> None:
    assert (repo().name, repo().visibility, repo().topics) == ("api", "private", ())
    assert repo("web").name == "web"


def test_the_fields_a_test_gives_are_the_repos() -> None:
    written = repo(visibility="public", topics=("config",), id=9, marks=MARKS, placing=TREE)
    assert (written.visibility, written.topics, written.id) == ("public", ("config",), 9)
    assert (written.marks, written.placing) == (MARKS, TREE)


def test_the_marks_are_the_trees_for_the_repo_api() -> None:
    assert address(repo(marks=MARKS, placing=TREE)) == "812044/api"
