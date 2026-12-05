"""The runner file, of any name, which `--runner` names: its folder is the runner's own."""

from pathlib import Path

import pytest
from tests.support.runner_repo import runner_repo

from treepos.core.files import Checkout, FileAt
from treepos.pipeline.errors import BootstrapError
from treepos.pipeline.runner_folder import runner_folder


def test_the_runners_folder_is_the_one_holding_its_file_and_is_named_after_it(
    tmp_path: Path,
) -> None:
    repo = runner_repo(tmp_path)
    folder = runner_folder(repo.runner)
    assert folder.path == (tmp_path / "acme-runner" / ".treepos").resolve()
    assert folder.file == FileAt(".treepos", Checkout(), "runner.yaml")


def test_a_runner_file_may_have_any_name(tmp_path: Path) -> None:
    repo = runner_repo(tmp_path)
    renamed = repo.runner.replace(repo.folder / "sandbox.yaml")
    assert runner_folder(renamed).file == FileAt(".treepos", Checkout(), "sandbox.yaml")


def test_a_runner_file_that_isnt_there_is_a_bootstrap_error(tmp_path: Path) -> None:
    repo = runner_repo(tmp_path)
    repo.runner.unlink()
    with pytest.raises(BootstrapError, match="no runner file"):
        runner_folder(repo.runner)
