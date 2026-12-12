"""The in-memory GitHub as a run reads it: loaded from a live-state file as the none renderer reads
YAML, and written back as it writes it, a file that can't be either a bootstrap error."""

from pathlib import Path

import pytest

from treepos.pipeline.errors import BootstrapError
from treepos.pipeline.memory_github import from_live_state, write_back, written


def test_a_state_written_back_is_what_the_file_then_holds(tmp_path: Path) -> None:
    path = tmp_path / "github.yaml"
    path.write_text("orgs: {acme: {teams: [{name: eng, privacy: closed}]}}\n", encoding="utf-8")
    github = from_live_state(path).github
    write_back(github, path)
    assert path.read_text(encoding="utf-8") == written(github)
    assert list(from_live_state(path).github.teams("acme")) == ["eng"]


def test_a_live_state_file_that_cant_be_read_is_a_bootstrap_error(tmp_path: Path) -> None:
    with pytest.raises(BootstrapError, match="there's no live state at"):
        from_live_state(tmp_path / "github.yaml")


def test_a_live_state_file_that_isnt_yaml_is_a_bootstrap_error_saying_where(
    tmp_path: Path,
) -> None:
    (tmp_path / "github.yaml").write_text("orgs: [", encoding="utf-8")
    with pytest.raises(BootstrapError, match=r"github.yaml:1"):
        from_live_state(tmp_path / "github.yaml")


def test_a_live_state_file_that_cant_be_written_is_a_bootstrap_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "github.yaml"
    path.write_text("orgs: {acme: {}}\n", encoding="utf-8")
    github = from_live_state(path).github

    def failing(self: Path, target: Path) -> Path:
        raise OSError("the disk is full")

    monkeypatch.setattr(Path, "replace", failing)
    with pytest.raises(BootstrapError, match="can't be written"):
        write_back(github, path)
