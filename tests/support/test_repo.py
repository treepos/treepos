"""The repo a test writes: named, and holding the fields the test gives it."""

from tests.support.repo import MARKS, RUN, VALUES, repo
from treepos.github.repository.as_read import managed
from treepos.github.repository.property_values import values_of


def test_a_repo_is_api_and_private_unless_a_test_says_otherwise() -> None:
    assert (repo().name, repo().visibility, repo().topics) == ("api", "private", ())
    assert repo("web").name == "web"


def test_the_fields_a_test_gives_are_the_repos() -> None:
    written = repo(visibility="public", topics=("config",), id=9, marks=MARKS)
    assert (written.visibility, written.topics, written.id) == ("public", ("config",), 9)
    assert written.marks == MARKS


def test_the_marks_are_the_trees_for_the_repo_api() -> None:
    assert MARKS.handle == "api"
    assert managed(repo(marks=MARKS), RUN)


def test_the_values_are_the_marks_as_github_holds_them() -> None:
    assert values_of(MARKS) == VALUES
