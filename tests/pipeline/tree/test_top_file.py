"""The top file, of any name, which a run is pointed at: its folder is the runner's own."""

from pathlib import Path

import pytest
from tests.support.runner_repo import runner_repo

from treepos.core.files import Checkout, FileAt
from treepos.pipeline.errors import BootstrapError
from treepos.pipeline.tree.top_file import top_file


def test_the_runners_folder_is_the_one_holding_the_top_file_and_is_named_after_it(
    tmp_path: Path,
) -> None:
    repo = runner_repo(tmp_path)
    top = top_file(repo.top)
    assert top.folder == (tmp_path / "acme-runner" / ".treepos").resolve()
    assert top.file == FileAt(".treepos", Checkout(), "org.yaml")


def test_a_top_file_may_have_any_name(tmp_path: Path) -> None:
    repo = runner_repo(tmp_path)
    renamed = repo.top.replace(repo.folder / "base.yaml")
    assert top_file(renamed).file == FileAt(".treepos", Checkout(), "base.yaml")


def test_a_top_file_that_isnt_there_is_a_bootstrap_error(tmp_path: Path) -> None:
    repo = runner_repo(tmp_path)
    repo.top.unlink()
    with pytest.raises(BootstrapError, match="no top file"):
        top_file(repo.top)
