"""Where a run reads live state: a live-state file, or live GitHub through a credential."""

from pathlib import Path

import httpx
import pytest
import respx
from tests.support.github_answers import API

from treepos.adapters.host.secrets import HostSecrets
from treepos.catalogue import OBJECT_TYPES
from treepos.core.paths import NodePath
from treepos.framework.run import Run
from treepos.github.organization.model import ADDRESS
from treepos.pipeline.credential import TokenVariable, fine_grained_pat
from treepos.pipeline.errors import BootstrapError, Instead
from treepos.pipeline.live import LiveGitHub, LiveStateFile, open_live
from treepos.ports.sign_in import Account

TREE = Run("1", NodePath(("acme",)))
PAT = fine_grained_pat("acme-treepos", ["TREEPOS_KEY"])  # the runner's credential


def test_a_live_state_file_is_read_by_the_in_memory_github_and_snapshotted(
    tmp_path: Path,
) -> None:
    (tmp_path / "github.yaml").write_text("orgs: {acme: {plan: team}}\n", encoding="utf-8")
    live = open_live(LiveStateFile(tmp_path / "github.yaml"), secrets=HostSecrets())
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
    live = open_live(LiveGitHub(TokenVariable("TREEPOS_TEST_TOKEN")), secrets=HostSecrets())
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
    live = open_live(LiveGitHub(PAT), secrets=HostSecrets(), org="acme")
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
    live = open_live(LiveGitHub(PAT), secrets=HostSecrets(), org="acme")
    assert set(live.write()) == set(OBJECT_TYPES)


@respx.mock
def test_live_github_read_with_a_raw_token_is_never_written_to(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("TREEPOS_TEST_TOKEN", "t0k")
    respx.get(f"{API}/user").mock(return_value=httpx.Response(200, json={"id": 7, "login": "bot"}))
    live = open_live(LiveGitHub(TokenVariable("TREEPOS_TEST_TOKEN")), secrets=HostSecrets())
    with pytest.raises(BootstrapError, match="never written to"):
        live.write()


@respx.mock  # with no route, so any request fails the test
def test_a_raw_token_that_isnt_one_stops_the_run_before_any_request_never_echoing_it() -> None:
    secrets = HostSecrets(environ={"T": "ghp_abc extra"})
    match = "the raw token's environment variable holds no token"
    with pytest.raises(BootstrapError, match=match) as raised:
        open_live(LiveGitHub(TokenVariable("T")), secrets=secrets)
    said = (raised.value, raised.value.__cause__, raised.value.__context__)
    assert all("ghp_abc" not in repr(each) for each in said)


def test_live_github_with_no_credential_cant_be_read_and_says_what_to_do() -> None:
    with pytest.raises(BootstrapError, match="the run is given none") as raised:
        open_live(LiveGitHub(), secrets=HostSecrets(environ={}))
    assert raised.value.instead is Instead.CREDENTIAL
