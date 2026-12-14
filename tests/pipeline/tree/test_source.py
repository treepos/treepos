"""Where a run reads the tree's files: the top file's folder from disk, other repos from GitHub."""

from pathlib import Path

import pytest
from tests.support.runner_repo import runner_repo

from treepos.adapters.memory_source import MemorySource
from treepos.core.files import Branch, FileAt
from treepos.pipeline.tree.source import TopSource
from treepos.pipeline.tree.top_file import top_file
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
    source = TopSource(top, ON_GITHUB)
    assert source.read(top.file) == repo.top.read_bytes().decode("utf-8")
    assert source.read(ELSEWHERE) == "kind: team\n"


def test_another_repo_with_no_github_signed_in_to_is_unresolved_saying_why(tmp_path: Path) -> None:
    with pytest.raises(SourceError, match="live-state file doesn't sign in"):
        TopSource(top_file(runner_repo(tmp_path).top)).read(ELSEWHERE)
