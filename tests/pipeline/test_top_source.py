"""Where a run reads the tree's files: the top file's folder from disk, other repos from GitHub."""

from pathlib import Path

import pytest
from tests.support.runner_repo import runner_repo

from treepos.adapters.memory_source import MemorySource
from treepos.core.files import Branch, FileAt
from treepos.pipeline.top_file import top_file
from treepos.pipeline.top_source import OtherRepos, TopSource
from treepos.ports.source import SourceError

ELSEWHERE = FileAt("acme/platform-config", Branch("main"), "teams/devs.yaml")
ON_GITHUB = MemorySource(
    {"acme/platform-config": {Branch("main"): {ELSEWHERE.path: "kind: team\n"}}}
)


def test_the_top_files_folder_is_read_from_disk_and_another_repo_from_github(
    tmp_path: Path,
) -> None:
    repo = runner_repo(tmp_path)
    top = top_file(repo.top)
    source = TopSource(top, OtherRepos(ON_GITHUB, "acme"))
    assert source.read(top.file) == repo.top.read_bytes().decode("utf-8")
    assert source.read(ELSEWHERE) == "kind: team\n"


def test_another_repo_with_no_github_signed_in_to_is_unresolved_saying_why(tmp_path: Path) -> None:
    with pytest.raises(SourceError, match="live-state file doesn't sign in"):
        TopSource(top_file(runner_repo(tmp_path).top)).read(ELSEWHERE)


@pytest.mark.parametrize(
    ("repo", "may_make"),
    [("acme/data", True), ("ACME/data", True), ("shared/data", False), ("data", False)],
    ids=["the org", "the org in another case", "another owner", "no owner"],
)
def test_the_tree_may_make_a_repo_whose_owner_is_its_org(repo: str, may_make: bool) -> None:
    assert OtherRepos(ON_GITHUB, "acme").may_make(repo) is may_make


def test_a_repo_named_on_its_own_is_in_the_trees_org() -> None:
    assert OtherRepos(ON_GITHUB, "acme").in_full("data") == "acme/data"
