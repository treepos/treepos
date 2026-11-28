"""Where a run reads live state: a live-state file, or live GitHub through a credential."""

from pathlib import Path

import httpx
import pytest
import respx
from tests.support.walk import built, written

from treepos.adapters.github_api.api import Account
from treepos.adapters.github_api.githubkit_api import GithubkitApi, client
from treepos.adapters.github_api.org_members import OrgMembersReader as GitHubOrgMembers
from treepos.adapters.github_api.team_members import TeamMembersReader as GitHubTeamMembers
from treepos.adapters.github_api.teams import TeamsReader as GitHubTeams
from treepos.adapters.memory_github.org_members import OrgMembersReader as MemoryOrgMembers
from treepos.adapters.memory_github.team_members import TeamMembersReader as MemoryTeamMembers
from treepos.adapters.memory_github.teams import TeamsReader as MemoryTeams
from treepos.catalogue import OBJECT_TYPES
from treepos.core.files import Branch, FileAt
from treepos.pipeline.errors import BootstrapError
from treepos.pipeline.live import Live, LiveGitHub, LiveStateFile, open_live
from treepos.pipeline.runner_repo import RunnerRepo
from treepos.pipeline.runner_repo_ref import RunnerRepoId, RunnerRepoName

REPO = RunnerRepo(Path("repo"), FileAt("repo", Branch("local"), ".treepos/runner.yaml"), "repo")


def test_a_live_state_file_is_read_by_the_in_memory_github_and_snapshotted(
    tmp_path: Path,
) -> None:
    (tmp_path / "github.yaml").write_text("orgs: {acme: {}}\n", encoding="utf-8")
    live = open_live(LiveStateFile(tmp_path / "github.yaml"), repo=REPO)
    assert set(live.read(None)) == set(OBJECT_TYPES)
    assert isinstance(live.read(None)["team"], MemoryTeams)
    assert isinstance(live.read(None)["org_member"], MemoryOrgMembers)
    assert isinstance(live.read(None)["team_member"], MemoryTeamMembers)
    assert live.snapshot is not None
    assert live.snapshot.startswith("sha256:")
    assert (live.preview, live.account) == ((), None)


@respx.mock
def test_live_github_is_read_through_the_api_with_a_raw_token_so_is_a_preview(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("TREEPOS_TEST_TOKEN", "t0k")
    respx.get("https://api.github.com/user").mock(
        return_value=httpx.Response(200, json={"id": 7, "login": "bot"})
    )
    live = open_live(LiveGitHub("env:TREEPOS_TEST_TOKEN"), repo=REPO)
    assert set(live.read(None)) == set(OBJECT_TYPES)
    assert isinstance(live.read(None)["team"], GitHubTeams)
    assert isinstance(live.read(None)["org_member"], GitHubOrgMembers)
    assert isinstance(live.read(None)["team_member"], GitHubTeamMembers)
    assert (live.snapshot, live.preview, live.account) == (None, ("raw_token",), Account(7, "bot"))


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
    assert set(live.read(None)) == set(OBJECT_TYPES)
    assert (live.snapshot, live.preview, live.account) == (None, (), Account(42, "acme-treepos"))


def test_a_live_state_file_names_its_runner_repo_and_no_other_may_be_given(
    tmp_path: Path,
) -> None:
    state = (
        "runner_repo: acme/acme-runner\norgs: {acme: {repos: [{id: 812044, name: acme-runner}]}}\n"
    )
    (tmp_path / "github.yaml").write_text(state, encoding="utf-8")
    assert open_live(LiveStateFile(tmp_path / "github.yaml"), repo=REPO).runner_repo == 812044
    with pytest.raises(BootstrapError, match="names its runner repo"):
        open_live(LiveStateFile(tmp_path / "github.yaml"), repo=REPO, runner_repo=RunnerRepoId(1))


@respx.mock
def test_live_github_is_told_the_runner_repo_by_id_or_by_a_name_it_looks_up_once(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("TREEPOS_TEST_TOKEN", "t0k")
    respx.get("https://api.github.com/user").mock(
        return_value=httpx.Response(200, json={"id": 7, "login": "bot"})
    )
    looked_up = respx.get("https://api.github.com/repos/acme/acme-runner").mock(
        return_value=httpx.Response(200, json={"id": 812044})
    )
    respx.get("https://api.github.com/repos/acme/nope").mock(
        return_value=httpx.Response(404, json={"message": "Not Found"})
    )
    source = LiveGitHub("env:TREEPOS_TEST_TOKEN")
    assert open_live(source, repo=REPO, runner_repo=RunnerRepoId(812044)).runner_repo == 812044
    assert not looked_up.called
    named = open_live(source, repo=REPO, runner_repo=RunnerRepoName("acme", "acme-runner"))
    assert (named.runner_repo, looked_up.call_count) == (812044, 1)
    assert open_live(source, repo=REPO).runner_repo is None
    with pytest.raises(BootstrapError, match="there's no repo acme/nope"):
        open_live(source, repo=REPO, runner_repo=RunnerRepoName("acme", "nope"))


def test_live_github_is_written_with_a_writer_for_each_type_but_never_read_with_a_raw_token(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from treepos.pipeline.live import _writers  # pyright: ignore[reportPrivateUsage]

    assert set(_writers(GithubkitApi(client("t0k")))) == set(OBJECT_TYPES)
    with pytest.raises(BootstrapError, match="never written to"):
        Live(lambda _: {}, None, ()).write()
