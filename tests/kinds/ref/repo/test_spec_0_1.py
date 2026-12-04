"""`ref/repo` 0.1: a repo by GitHub's name, a path from its root, and a revision."""

from typing import Any

import pytest
from pydantic import ValidationError

from treepos.kinds.ref.repo.spec_0_1 import RefRepoSpec0_1

MAIN = {"kind": "revision/branch", "version": "0.1.0", "spec": {"name": "main"}}


def spec(**fields: Any) -> RefRepoSpec0_1:
    return RefRepoSpec0_1.model_validate({"repo": "web", "path": "a.yaml", "at": MAIN} | fields)


@pytest.mark.parametrize("repo", ["web", "platform-config", "my_repo.v2", "other-org/config"])
def test_a_repo_is_its_name_or_owner_slash_name(repo: str) -> None:
    assert spec(repo=repo).repo == repo


@pytest.mark.parametrize("repo", ["a b", ".", "..", "acme/..", "web.git", "a" * 101, "a/b/c"])
def test_a_name_github_refuses_is_refused(repo: str) -> None:
    with pytest.raises(ValidationError, match="isn't a repo name"):
        spec(repo=repo)


def test_a_path_is_from_the_repos_root_normalised() -> None:
    assert spec(path="./a/../b.yaml").path == "b.yaml"


@pytest.mark.parametrize(
    ("path", "problem"),
    [
        ("../x.yaml", "leaves the repo"),
        ("/x.yaml", "must be a relative path"),
        ("repos/", "folder"),
    ],
)
def test_a_path_out_of_the_repo_or_to_a_folder_is_refused(path: str, problem: str) -> None:
    with pytest.raises(ValidationError, match=problem):
        spec(path=path)
