"""Where a run reads live state: a live-state file, or live GitHub through a credential."""

from pathlib import Path

import httpx
import pytest
import respx
from tests.support.walk import built, written

from treepos.adapters.github_api.api import Account
from treepos.adapters.github_api.githubkit_api import GithubkitApi, client
from treepos.adapters.github_api.org_members import OrgMembersReader as GitHubOrgMembers
from treepos.adapters.github_api.organization import OrgReader as GitHubOrg
from treepos.adapters.github_api.team_members import TeamMembersReader as GitHubTeamMembers
from treepos.adapters.github_api.teams import TeamsReader as GitHubTeams
from treepos.adapters.memory_github.org_members import OrgMembersReader as MemoryOrgMembers
from treepos.adapters.memory_github.organization import OrgReader as MemoryOrg
from treepos.adapters.memory_github.team_members import TeamMembersReader as MemoryTeamMembers
from treepos.adapters.memory_github.teams import TeamsReader as MemoryTeams
from treepos.catalogue import OBJECT_TYPES
from treepos.core.files import Checkout, FileAt
from treepos.github.organization.model import ADDRESS, Org
from treepos.github.repository.model import Placing
from treepos.pipeline.errors import BootstrapError
from treepos.pipeline.live import Live, LiveGitHub, LiveStateFile, open_live
from treepos.pipeline.runner_folder import RunnerFolder

TREE = Placing("1", "1")
FOLDER = RunnerFolder(Path("repo"), FileAt("repo", Checkout(), ".treepos/runner.yaml"))


def test_a_live_state_file_is_read_by_the_in_memory_github_and_snapshotted(
    tmp_path: Path,
) -> None:
    (tmp_path / "github.yaml").write_text("orgs: {acme: {plan: team}}\n", encoding="utf-8")
    live = open_live(LiveStateFile(tmp_path / "github.yaml"), folder=FOLDER)
    assert isinstance(live.read(TREE)["organization"], MemoryOrg)
    assert live.read(TREE)["organization"].read("acme") == {ADDRESS: Org(plan="team")}
    assert set(live.read(TREE)) == set(OBJECT_TYPES)
    assert isinstance(live.read(TREE)["team"], MemoryTeams)
    assert isinstance(live.read(TREE)["org_member"], MemoryOrgMembers)
    assert isinstance(live.read(TREE)["team_member"], MemoryTeamMembers)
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
    live = open_live(LiveGitHub("env:TREEPOS_TEST_TOKEN"), folder=FOLDER)
    assert set(live.read(TREE)) == set(OBJECT_TYPES)
    assert isinstance(live.read(TREE)["team"], GitHubTeams)
    assert isinstance(live.read(TREE)["org_member"], GitHubOrgMembers)
    assert isinstance(live.read(TREE)["team_member"], GitHubTeamMembers)
    assert isinstance(live.read(TREE)["organization"], GitHubOrg)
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
    runner, _ = built(written("runner", "acme-runner", tree="812044", top=top, credential=pat))
    live = open_live(LiveGitHub("runner"), folder=FOLDER, runner=runner)
    assert set(live.read(TREE)) == set(OBJECT_TYPES)
    assert isinstance(live.read(TREE)["organization"], GitHubOrg)
    assert (live.snapshot, live.preview, live.account) == (None, (), Account(42, "acme-treepos"))


def test_live_github_is_written_with_a_writer_for_each_type_but_never_read_with_a_raw_token(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from treepos.adapters.github_api.repos import AloneReads
    from treepos.pipeline.live import _writers  # pyright: ignore[reportPrivateUsage]

    assert set(_writers(GithubkitApi(client("t0k")), AloneReads())) == set(OBJECT_TYPES)
    with pytest.raises(BootstrapError, match="never written to"):
        Live(lambda _: {}, None, ()).write()
