"""A runner repo named by owner and name, as `--runner-repo` takes it."""

import pytest

from treepos.pipeline.runner_repo_ref import RunnerRepoName, parse_name


def test_owner_and_name_name_a_repo() -> None:
    assert parse_name("acme/acme-runner") == RunnerRepoName("acme", "acme-runner")
    assert str(RunnerRepoName("acme", "acme-runner")) == "acme/acme-runner"


@pytest.mark.parametrize("text", ["acme", "acme/", "/x", "a/b/c"])
def test_anything_else_isnt_a_repos_name(text: str) -> None:
    with pytest.raises(ValueError, match="owner/name"):
        parse_name(text)
