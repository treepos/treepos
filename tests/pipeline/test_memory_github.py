"""The in-memory GitHub as a run reads it: loaded from a live-state file, a reader for each type."""

from pathlib import Path

import pytest

from treepos.adapters.memory_github.live_state import load
from treepos.catalogue import OBJECT_TYPES
from treepos.github.repository.model import Placing
from treepos.pipeline.errors import BootstrapError
from treepos.pipeline.memory_github import from_live_state, readers, write_back, writers


def test_there_is_a_reader_for_each_object_type_the_catalogue_holds_and_no_other(
    tmp_path: Path,
) -> None:
    (tmp_path / "github.yaml").write_text("orgs: {acme: {}}\n", encoding="utf-8")
    github = from_live_state(tmp_path / "github.yaml").github
    assert set(readers(github, Placing("1", "1"))) == set(OBJECT_TYPES) == set(writers(github))


def test_a_snapshot_is_the_files_digest_so_changes_with_any_byte(tmp_path: Path) -> None:
    path = tmp_path / "github.yaml"
    path.write_text("orgs: {acme: {}}\n", encoding="utf-8")
    first = from_live_state(path).snapshot
    path.write_text("orgs: {acme: {}} \n", encoding="utf-8")
    assert first.startswith("sha256:")
    assert from_live_state(path).snapshot != first


def test_a_state_written_back_is_what_the_file_then_holds(tmp_path: Path) -> None:
    path = tmp_path / "github.yaml"
    path.write_text("orgs: {acme: {teams: [{name: eng, privacy: closed}]}}\n", encoding="utf-8")
    github = from_live_state(path).github
    write_back(github, path)
    assert list(load(path.read_text(encoding="utf-8"), file="x").teams("acme")) == ["eng"]


def test_a_missing_live_state_file_is_a_bootstrap_error(tmp_path: Path) -> None:
    with pytest.raises(BootstrapError, match="there's no live state at"):
        from_live_state(tmp_path / "github.yaml")


def test_a_live_state_file_that_isnt_utf8_is_a_bootstrap_error(tmp_path: Path) -> None:
    (tmp_path / "github.yaml").write_bytes(b"\xff\xfe")
    with pytest.raises(BootstrapError, match="can't be read"):
        from_live_state(tmp_path / "github.yaml")


def test_a_live_state_github_couldnt_hold_is_a_bootstrap_error(tmp_path: Path) -> None:
    (tmp_path / "github.yaml").write_text("orgs: [", encoding="utf-8")
    with pytest.raises(BootstrapError, match=r"github.yaml:1"):
        from_live_state(tmp_path / "github.yaml")
