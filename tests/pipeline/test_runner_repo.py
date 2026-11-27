"""The runner repo, found from its runner file, `.treepos/runner.yaml`."""

from pathlib import Path

import pytest

from treepos.core.files import Branch, FileAt
from treepos.pipeline.errors import BootstrapError
from treepos.pipeline.runner_repo import runner_repo


def runner_file(tmp_path: Path) -> Path:
    path = tmp_path / "acme-runner" / ".treepos" / "runner.yaml"
    path.parent.mkdir(parents=True)
    path.write_text("kind: runner\n", encoding="utf-8")
    return path


def test_the_repo_is_the_folder_holding_treepos_and_is_named_after_it(tmp_path: Path) -> None:
    repo = runner_repo(runner_file(tmp_path))
    assert repo.folder == (tmp_path / "acme-runner").resolve()
    assert repo.file == FileAt("acme-runner", Branch("local"), ".treepos/runner.yaml")


def test_the_folder_is_reported_as_it_was_named_so_a_result_reads_the_same_anywhere(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    runner_file(tmp_path)
    monkeypatch.chdir(tmp_path)
    assert runner_repo(Path("acme-runner/.treepos/runner.yaml")).source == (
        "acme-runner",
        "acme-runner",
    )
    monkeypatch.chdir(tmp_path / "acme-runner")
    assert runner_repo(Path(".treepos/runner.yaml")).source == ("acme-runner", ".")


def test_a_file_elsewhere_isnt_a_runner_file(tmp_path: Path) -> None:
    other = runner_file(tmp_path).with_name("other.yaml")
    other.write_text("kind: runner\n", encoding="utf-8")
    with pytest.raises(BootstrapError, match="isn't a runner file"):
        runner_repo(other)


def test_a_runner_file_that_isnt_there_is_a_bootstrap_error(tmp_path: Path) -> None:
    path = runner_file(tmp_path)
    path.unlink()
    with pytest.raises(BootstrapError, match="no runner file"):
        runner_repo(path)
