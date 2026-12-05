"""Whether a declared repo can have its name: not where another repo has it."""

import pytest
from tests.support.repo import MARKS, TREE, repo

from treepos.github.repository.clash import clash
from treepos.github.repository.marks import Marks
from treepos.github.repository.model import Repo

API = repo(marks=MARKS, placing=TREE)


def test_the_repo_it_pairs_with_may_have_the_name_and_a_free_name_is_free() -> None:
    live = {"812044/api": repo("API", id=9, marks=MARKS, placing=TREE)}
    assert clash(API, live, "812044/api") is None
    assert clash(API, {"name:web": repo("web", placing=TREE)}, None) is None


@pytest.mark.parametrize(
    ("whose", "taken"),
    [
        ("which no tree marks", repo("Api", placing=TREE)),
        (
            "which this tree marks for node 812044/old, as api",
            repo(marks=Marks("812044", "812044/old", "api"), placing=TREE),
        ),
        ("which tree 99 marks", repo(marks=Marks("99", "99", "api"), placing=TREE)),
    ],
    ids=["unmarked", "this tree's other node", "another tree's"],
)
def test_another_repo_with_the_name_is_a_clash_saying_whose_it_is(whose: str, taken: Repo) -> None:
    assert clash(API, {"other": taken}, "812044/api") == (
        f"api is taken: GitHub has the repo {taken.name}, {whose}"
    )
