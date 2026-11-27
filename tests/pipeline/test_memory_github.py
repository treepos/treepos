"""The in-memory GitHub as a run reads it: loaded from a live-state file, a reader for each type."""

from pathlib import Path

import pytest

from treepos.catalogue import OBJECT_TYPES
from treepos.pipeline.errors import BootstrapError
from treepos.pipeline.memory_github import from_live_state, readers


def test_there_is_a_reader_for_each_object_type_the_catalogue_holds_and_no_other(
    tmp_path: Path,
) -> None:
    (tmp_path / "github.yaml").write_text("orgs: {acme: {}}\n", encoding="utf-8")
    assert set(readers(from_live_state(tmp_path / "github.yaml"))) == set(OBJECT_TYPES)


def test_a_missing_live_state_file_is_a_bootstrap_error(tmp_path: Path) -> None:
    with pytest.raises(BootstrapError, match="can't be read"):
        from_live_state(tmp_path / "github.yaml")


def test_a_live_state_file_that_isnt_utf8_is_a_bootstrap_error(tmp_path: Path) -> None:
    (tmp_path / "github.yaml").write_bytes(b"\xff\xfe")
    with pytest.raises(BootstrapError, match="can't be read"):
        from_live_state(tmp_path / "github.yaml")


def test_a_live_state_github_couldnt_hold_is_a_bootstrap_error(tmp_path: Path) -> None:
    (tmp_path / "github.yaml").write_text("orgs: [", encoding="utf-8")
    with pytest.raises(BootstrapError, match=r"github.yaml:1"):
        from_live_state(tmp_path / "github.yaml")
