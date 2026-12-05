"""Where a run reads the tree's files: the runner's folder from disk, other repos from GitHub."""

from pathlib import Path

import pytest
from tests.support.runner_repo import runner_repo

from treepos.adapters.memory_source import MemorySource
from treepos.core.files import Branch, FileAt
from treepos.pipeline.runner_folder import runner_folder
from treepos.pipeline.runner_source import RunnerSource
from treepos.ports.source import SourceError

ELSEWHERE = FileAt("platform-config", Branch("main"), "teams/devs.yaml")


def test_the_runners_folder_is_read_from_disk_and_another_repo_from_github(tmp_path: Path) -> None:
    repo = runner_repo(tmp_path)
    runner = runner_folder(repo.runner)
    github = MemorySource({ELSEWHERE.repo: {ELSEWHERE.revision: {ELSEWHERE.path: "kind: team\n"}}})
    source = RunnerSource(runner, github)
    on_disk = (repo.folder / "org.yaml").read_bytes().decode("utf-8")
    assert source.read(runner.file.beside("org.yaml")) == on_disk
    assert source.read(ELSEWHERE) == "kind: team\n"


def test_another_repo_with_no_github_signed_in_to_is_unresolved_saying_why(tmp_path: Path) -> None:
    with pytest.raises(SourceError, match="live-state file doesn't sign in"):
        RunnerSource(runner_folder(runner_repo(tmp_path).runner)).read(ELSEWHERE)
