"""Where a run reads live state: a live-state file, or live GitHub through a credential."""

from pathlib import Path

import httpx
import pytest
import respx
from tests.support.github_answers import API
from tests.support.org import organization
from tests.support.runner import pat, runner
from tests.support.walk import built_ok

from treepos.adapters.github_api.api.account import Account
from treepos.adapters.host.secrets import HostSecrets
from treepos.catalogue import OBJECT_TYPES
from treepos.core.files import Checkout, FileAt
from treepos.core.paths import NodePath
from treepos.framework.run import Run
from treepos.github.organization.model import ADDRESS
from treepos.pipeline.errors import BootstrapError
from treepos.pipeline.live import LiveGitHub, LiveStateFile, open_live
from treepos.pipeline.runner_folder import RunnerFolder

TREE = Run("1", NodePath(("acme",)))
FOLDER = RunnerFolder(Path("repo"), FileAt("repo", Checkout(), ".treepos/runner.yaml"))


def test_a_live_state_file_is_read_by_the_in_memory_github_and_snapshotted(
    tmp_path: Path,
) -> None:
    (tmp_path / "github.yaml").write_text("orgs: {acme: {plan: team}}\n", encoding="utf-8")
    live = open_live(LiveStateFile(tmp_path / "github.yaml"), folder=FOLDER, secrets=HostSecrets())
    assert set(live.read(TREE)) == set(OBJECT_TYPES)
    assert live.read(TREE)["organization"].read("acme")[ADDRESS].plan == "team"
    assert live.snapshot is not None
    assert live.snapshot.startswith("sha256:")
    assert (live.preview, live.account) == ((), None)


@respx.mock
def test_live_github_is_read_through_the_api_with_a_raw_token_so_is_a_preview(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("TREEPOS_TEST_TOKEN", "t0k")
    respx.get(f"{API}/user").mock(return_value=httpx.Response(200, json={"id": 7, "login": "bot"}))
    teams = respx.get(f"{API}/orgs/acme/teams").mock(return_value=httpx.Response(200, json=[]))
    live = open_live(LiveGitHub("env:TREEPOS_TEST_TOKEN"), folder=FOLDER, secrets=HostSecrets())
    assert set(live.read(TREE)) == set(OBJECT_TYPES)
    live.read(TREE)["team"].read("acme")
    assert teams.calls.last.request.headers["Authorization"].endswith("t0k")
    assert (live.snapshot, live.preview, live.account) == (None, ("raw_token",), Account(7, "bot"))


@respx.mock
def test_live_github_read_with_the_runners_credential_is_no_preview(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("TREEPOS_KEY", "k-secret")
    respx.get(f"{API}/user").mock(
        return_value=httpx.Response(200, json={"id": 42, "login": "acme-treepos"})
    )
    teams = respx.get(f"{API}/orgs/acme/teams").mock(return_value=httpx.Response(200, json=[]))
    top = built_ok(runner(organization(), credential=pat("acme-treepos", "TREEPOS_KEY")))
    live = open_live(LiveGitHub("runner"), folder=FOLDER, secrets=HostSecrets(), runner=top)
    assert set(live.read(TREE)) == set(OBJECT_TYPES)
    live.read(TREE)["team"].read("acme")
    assert teams.calls.last.request.headers["Authorization"].endswith("k-secret")
    assert (live.snapshot, live.preview, live.account) == (None, (), Account(42, "acme-treepos"))


@respx.mock
def test_live_github_is_written_with_a_writer_for_each_type_signed_in_with_the_runners_credential(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("TREEPOS_KEY", "k-secret")
    respx.get(f"{API}/user").mock(
        return_value=httpx.Response(200, json={"id": 42, "login": "acme-treepos"})
    )
    top = built_ok(runner(organization(), credential=pat("acme-treepos", "TREEPOS_KEY")))
    live = open_live(LiveGitHub("runner"), folder=FOLDER, secrets=HostSecrets(), runner=top)
    assert set(live.write()) == set(OBJECT_TYPES)


@respx.mock
def test_live_github_read_with_a_raw_token_is_never_written_to(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("TREEPOS_TEST_TOKEN", "t0k")
    respx.get(f"{API}/user").mock(return_value=httpx.Response(200, json={"id": 7, "login": "bot"}))
    live = open_live(LiveGitHub("env:TREEPOS_TEST_TOKEN"), folder=FOLDER, secrets=HostSecrets())
    with pytest.raises(BootstrapError, match="never written to"):
        live.write()
