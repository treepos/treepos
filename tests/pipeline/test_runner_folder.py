"""The runner file, of any name, which `--runner` names: its folder is the runner's own."""

from pathlib import Path

import pytest

from treepos.core.files import Branch, FileAt
from treepos.pipeline.errors import BootstrapError
from treepos.pipeline.runner_folder import runner_folder


def runner_file(tmp_path: Path, name: str = "runner.yaml") -> Path:
    path = tmp_path / "acme-runner" / ".treepos" / name
    path.parent.mkdir(parents=True)
    path.write_text("kind: runner\n", encoding="utf-8")
    return path


def test_the_runners_folder_is_the_one_holding_its_file_and_is_named_after_it(
    tmp_path: Path,
) -> None:
    folder = runner_folder(runner_file(tmp_path))
    assert folder.path == (tmp_path / "acme-runner" / ".treepos").resolve()
    assert folder.file == FileAt(".treepos", Branch("local"), "runner.yaml")


def test_a_runner_file_may_have_any_name(tmp_path: Path) -> None:
    folder = runner_folder(runner_file(tmp_path, "sandbox.yaml"))
    assert folder.file == FileAt(".treepos", Branch("local"), "sandbox.yaml")


def test_the_folder_is_reported_as_it_was_named_so_a_result_reads_the_same_anywhere(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    runner_file(tmp_path)
    monkeypatch.chdir(tmp_path)
    assert runner_folder(Path("acme-runner/.treepos/runner.yaml")).source == (
        ".treepos",
        "acme-runner/.treepos",
    )
    monkeypatch.chdir(tmp_path / "acme-runner" / ".treepos")
    assert runner_folder(Path("runner.yaml")).source == (".treepos", ".")


def test_a_runner_file_that_isnt_there_is_a_bootstrap_error(tmp_path: Path) -> None:
    path = runner_file(tmp_path)
    path.unlink()
    with pytest.raises(BootstrapError, match="no runner file"):
        runner_folder(path)
