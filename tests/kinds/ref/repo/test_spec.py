"""`ref/repo`: a repo by GitHub's name, a path from its root, and a revision."""

from typing import Any

import pytest
from pydantic import ValidationError

from treepos.kinds.ref.repo.spec import RefRepoSpec

MAIN = {"kind": "revision/branch", "spec": {"name": "main"}}


def spec(**fields: Any) -> RefRepoSpec:
    return RefRepoSpec.model_validate({"repo": "web", "path": "a.yaml", "at": MAIN} | fields)


@pytest.mark.parametrize("repo", ["web", "platform-config", "my_repo.v2", "other-org/config"])
def test_a_repo_is_its_name_or_owner_slash_name(repo: str) -> None:
    assert spec(repo=repo).repo == repo


@pytest.mark.parametrize(
    "repo", ["a b", ".", "..", "acme/..", "web.git", "a" * 101, "a/b/c", "/web"]
)
def test_a_name_github_refuses_is_refused(repo: str) -> None:
    with pytest.raises(ValidationError, match="isn't a repo name"):
        spec(repo=repo)


def test_a_path_is_from_the_repos_root_normalised() -> None:
    assert spec(path="./a/../b.yaml").path == "b.yaml"


def test_a_path_core_files_refuses_is_refused_at_the_field() -> None:
    with pytest.raises(ValidationError) as refused:
        spec(path="../x.yaml")
    assert [error["loc"] for error in refused.value.errors()] == [("path",)]
