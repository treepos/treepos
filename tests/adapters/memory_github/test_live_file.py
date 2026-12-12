"""A live-state file on disk: read whole, with its snapshot, and written back whole."""

from pathlib import Path

import pytest

from treepos.adapters.memory_github import live_file
from treepos.adapters.memory_github.live_state import LiveStateError
from treepos.adapters.renderer_none.emit import emit
from treepos.adapters.renderer_none.parse import parse


def test_a_snapshot_is_the_files_digest_so_changes_with_any_byte(tmp_path: Path) -> None:
    path = tmp_path / "github.yaml"
    path.write_text("orgs: {acme: {}}\n", encoding="utf-8")
    first = live_file.read(path, parse=parse).snapshot
    path.write_text("orgs: {acme: {}} \n", encoding="utf-8")
    assert first.startswith("sha256:")
    assert live_file.read(path, parse=parse).snapshot != first


def test_a_state_written_back_is_what_the_file_then_holds(tmp_path: Path) -> None:
    path = tmp_path / "github.yaml"
    path.write_text("orgs: {acme: {teams: [{name: eng, privacy: closed}]}}\n", encoding="utf-8")
    github = live_file.read(path, parse=parse).github
    live_file.write(github, path, emit=emit)
    assert list(live_file.read(path, parse=parse).github.teams("acme")) == ["eng"]
    assert [p.name for p in tmp_path.iterdir()] == ["github.yaml"]


def test_a_write_that_fails_leaves_the_file_as_it_was(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "github.yaml"
    path.write_text("orgs: {acme: {}}\n", encoding="utf-8")
    github = live_file.read(path, parse=parse).github

    def failing(self: Path, target: Path) -> Path:
        raise OSError("the disk is full")

    monkeypatch.setattr(Path, "replace", failing)
    with pytest.raises(LiveStateError, match="can't be written: the disk is full"):
        live_file.write(github, path, emit=emit)
    assert path.read_text(encoding="utf-8") == "orgs: {acme: {}}\n"
    assert [p.name for p in tmp_path.iterdir()] == ["github.yaml"]


def test_a_missing_file_says_theres_no_live_state(tmp_path: Path) -> None:
    with pytest.raises(LiveStateError, match="there's no live state at"):
        live_file.read(tmp_path / "github.yaml", parse=parse)


def test_a_file_that_isnt_utf8_cant_be_read(tmp_path: Path) -> None:
    (tmp_path / "github.yaml").write_bytes(b"\xff\xfe")
    with pytest.raises(LiveStateError, match="can't be read"):
        live_file.read(tmp_path / "github.yaml", parse=parse)


def test_a_file_that_doesnt_parse_says_where(tmp_path: Path) -> None:
    (tmp_path / "github.yaml").write_text("orgs: [", encoding="utf-8")
    with pytest.raises(LiveStateError, match=r"github.yaml:1"):
        live_file.read(tmp_path / "github.yaml", parse=parse)
