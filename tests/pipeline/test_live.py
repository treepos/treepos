"""Where a run reads live state: a live-state file, or live GitHub through a credential."""

from pathlib import Path

import httpx
import pytest
import respx
from tests.support.walk import built, written

from treepos.adapters.github_api.org_members import OrgMembersReader as GitHubOrgMembers
from treepos.adapters.github_api.team_members import TeamMembersReader as GitHubTeamMembers
from treepos.adapters.github_api.teams import TeamsReader as GitHubTeams
from treepos.adapters.memory_github.org_members import OrgMembersReader as MemoryOrgMembers
from treepos.adapters.memory_github.team_members import TeamMembersReader as MemoryTeamMembers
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
    assert set(live.readers) == set(OBJECT_TYPES)
    assert isinstance(live.readers["team"], MemoryTeams)
    assert isinstance(live.readers["org_member"], MemoryOrgMembers)
    assert isinstance(live.readers["team_member"], MemoryTeamMembers)
    assert live.snapshot is not None
    assert live.snapshot.startswith("sha256:")
    assert (live.preview, live.identity) == ((), None)


@respx.mock
def test_live_github_is_read_through_the_api_with_a_raw_token_so_is_a_preview(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("TREEPOS_TEST_TOKEN", "t0k")
    respx.get("https://api.github.com/user").mock(
        return_value=httpx.Response(200, json={"id": 7, "login": "bot"})
    )
    live = open_live(LiveGitHub("env:TREEPOS_TEST_TOKEN"), repo=REPO)
    assert set(live.readers) == set(OBJECT_TYPES)
    assert isinstance(live.readers["team"], GitHubTeams)
    assert isinstance(live.readers["org_member"], GitHubOrgMembers)
    assert isinstance(live.readers["team_member"], GitHubTeamMembers)
    assert (live.snapshot, live.preview, live.identity) == (None, ("raw_token",), 7)


@respx.mock
def test_live_github_read_with_the_runners_credential_is_no_preview(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("TREEPOS_KEY", "k-secret")
    respx.get("https://api.github.com/user").mock(
        return_value=httpx.Response(200, json={"id": 42, "login": "acme-treepos"})
    )
    key = {"from": written("runner_secret/environment_secret", secret="TREEPOS_KEY")}
    pat = written("credential/fine_grained_pat", keys=[key], account="acme-treepos")
    top = written(
        "organization", "acme", github={"login": "acme", "owners": ["will"]}, break_glass=["will"]
    )
    runner, _ = built(written("runner", "acme-runner", top=top, credential=pat))
    live = open_live(LiveGitHub("runner"), repo=REPO, runner=runner)
    assert set(live.readers) == set(OBJECT_TYPES)
    assert (live.snapshot, live.preview, live.identity) == (None, (), 42)
