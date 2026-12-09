"""The repo a test writes: named, and holding the fields the test gives it."""

from tests.support.repo import MARKS, TREE_ID, repo
from treepos.github.repository.model import managed


def test_a_repo_is_api_and_private_unless_a_test_says_otherwise() -> None:
    assert (repo().name, repo().visibility, repo().topics) == ("api", "private", ())
    assert repo("web").name == "web"


def test_the_fields_a_test_gives_are_the_repos() -> None:
    written = repo(visibility="public", topics=("config",), id=9, marks=MARKS, read_by=TREE_ID)
    assert (written.visibility, written.topics, written.id) == ("public", ("config",), 9)
    assert (written.marks, written.read_by) == (MARKS, TREE_ID)


def test_the_marks_are_the_trees_for_the_repo_api() -> None:
    assert MARKS.handle == "api"
    assert managed(repo(marks=MARKS, read_by=TREE_ID))
