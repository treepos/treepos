"""Where a run reads live state: a live-state file, or live GitHub through a credential."""

from pathlib import Path

import pytest

from treepos.adapters.github_api.teams import TeamsReader as GitHubTeams
from treepos.adapters.memory_github.teams import TeamsReader as MemoryTeams
from treepos.catalogue import OBJECT_TYPES
from treepos.core.files import Branch, FileAt
from treepos.pipeline.live import LiveGitHub, LiveStateFile, open_live
from treepos.pipeline.runner_repo import RunnerRepo

REPO = RunnerRepo(Path("repo"), FileAt("repo", Branch("local"), ".treepos/runner.yaml"), "repo")


def test_a_live_state_file_is_read_by_the_in_memory_github_and_snapshotted(
    tmp_path: Path,
) -> None:
    (tmp_path / "github.yaml").write_text("orgs: {acme: {}}\n", encoding="utf-8")
    live = open_live(LiveStateFile(tmp_path / "github.yaml"), repo=REPO)
    assert all(isinstance(reader, MemoryTeams) for reader in live.readers.values())
    assert live.snapshot is not None
    assert live.snapshot.startswith("sha256:")
    assert live.preview == ()


def test_live_github_is_read_through_the_api_with_a_raw_token_so_is_a_preview(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("TREEPOS_TEST_TOKEN", "t0k")
    live = open_live(LiveGitHub("env:TREEPOS_TEST_TOKEN"), repo=REPO)
    assert set(live.readers) == set(OBJECT_TYPES)
    assert all(isinstance(reader, GitHubTeams) for reader in live.readers.values())
    assert (live.snapshot, live.preview) == (None, ("raw_token",))
