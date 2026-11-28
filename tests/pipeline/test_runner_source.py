"""Where a run reads the tree's files: the runner's folder from disk, other repos from GitHub."""

from pathlib import Path

import pytest

from treepos.adapters.memory_source import MemorySource
from treepos.core.files import Branch, FileAt
from treepos.pipeline.runner_folder import runner_folder
from treepos.pipeline.runner_source import RunnerSource
from treepos.ports.source import SourceError

ELSEWHERE = FileAt("platform-config", Branch("main"), "teams/devs.yaml")


def folder(tmp_path: Path) -> Path:
    runner = tmp_path / "acme-runner" / ".treepos" / "runner.yaml"
    runner.parent.mkdir(parents=True)
    runner.write_bytes(b"kind: runner\n")
    (runner.parent / "org.yaml").write_bytes(b"kind: organization\n")
    return runner


def test_the_runners_folder_is_read_from_disk_and_another_repo_from_github(tmp_path: Path) -> None:
    runner = runner_folder(folder(tmp_path))
    github = MemorySource({ELSEWHERE.repo: {ELSEWHERE.revision: {ELSEWHERE.path: "kind: team\n"}}})
    source = RunnerSource(runner, github)
    assert source.read(runner.file.beside("org.yaml")) == "kind: organization\n"
    assert source.read(ELSEWHERE) == "kind: team\n"


def test_another_repo_with_no_github_signed_in_to_is_unresolved_saying_why(tmp_path: Path) -> None:
    with pytest.raises(SourceError, match="live-state file doesn't sign in"):
        RunnerSource(runner_folder(folder(tmp_path))).read(ELSEWHERE)
