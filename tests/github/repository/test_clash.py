"""Whether a declared repo can have its name: not where another repo has it."""

from treepos.github.repository.clash import clash
from treepos.github.repository.marks import Marks
from treepos.github.repository.model import Placing, Repo

TREE = Placing("812044", "812044")
API = Repo("api", marks=Marks("812044", "812044", "api"), placing=TREE)


def test_the_repo_it_pairs_with_may_have_the_name_and_a_free_name_is_free() -> None:
    live = {"812044/api": Repo("API", id=9, marks=API.marks, placing=TREE)}
    assert clash(API, live, "812044/api") is None
    assert clash(API, {"name:web": Repo("web", placing=TREE)}, None) is None


def test_another_repo_with_the_name_is_a_clash_saying_whose_it_is() -> None:
    cases = {
        "which no tree marks": Repo("Api", placing=TREE),
        "which this tree marks for node 812044/old, as api": Repo(
            "api", marks=Marks("812044", "812044/old", "api"), placing=TREE
        ),
        "which tree 99 marks": Repo("api", marks=Marks("99", "99", "api"), placing=TREE),
    }
    for whose, repo in cases.items():
        assert clash(API, {"other": repo}, "812044/api") == (
            f"api is taken: GitHub has the repo {repo.name}, {whose}"
        )
