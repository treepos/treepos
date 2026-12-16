"""Where a run reads live state: a live-state file, or live GitHub through a credential."""

from pathlib import Path

import httpx
import pytest
import respx
from tests.support.github_answers import API, repository
from tests.support.githubkit_client import ORG_REPOS
from tests.support.repo import MARKS, VALUES

from treepos.adapters.host.secrets import HostSecrets
from treepos.catalogue import OBJECT_TYPES
from treepos.core.codes import Code
from treepos.core.findings import Finding
from treepos.core.paths import NodePath
from treepos.framework.run import Run
from treepos.github.organization.model import ADDRESS
from treepos.pipeline.errors import BootstrapError
from treepos.pipeline.sign_in.credential import TokenVariable, fine_grained_pat
from treepos.pipeline.sign_in.live import LiveGitHub, LiveStateFile, open_live
from treepos.ports.github import ReadError
from treepos.ports.sign_in import Account

TREE = Run(NodePath(("acme",)))
PAT = fine_grained_pat(["TREEPOS_KEY"])  # the runner's credential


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
    live = open_live(LiveGitHub(PAT), secrets=HostSecrets())
    assert set(live.read(TREE)) == set(OBJECT_TYPES)
    live.read(TREE)["team"].read("acme")
    assert teams.calls.last.request.headers["Authorization"].endswith("k-secret")
    assert (live.snapshot, live.preview, live.account) == (None, (), Account(42, "acme-treepos"))


def live_github_holding_api(monkeypatch: pytest.MonkeyPatch, values: dict[str, str]) -> None:
    """Live GitHub, whose one repo `api` holds the custom property `values`."""
    monkeypatch.setenv("TREEPOS_KEY", "k-secret")
    respx.get(f"{API}/user").mock(
        return_value=httpx.Response(200, json={"id": 42, "login": "acme-treepos"})
    )
    respx.get(ORG_REPOS).mock(
        return_value=httpx.Response(200, json=[repository(9, "api", topics=[])])
    )
    held = [{"property_name": name, "value": value} for name, value in values.items()]
    respx.get(f"{API}/orgs/acme/properties/values").mock(
        return_value=httpx.Response(
            200,
            json=[
                {
                    "repository_id": 9,
                    "repository_name": "api",
                    "repository_full_name": "acme/api",
                    "properties": held,
                }
            ],
        )
    )
    answer = repository(9, "api", topics=[], custom_properties={})
    respx.get(f"{API}/repos/acme/api").mock(return_value=httpx.Response(200, json=answer))


@respx.mock
def test_live_githubs_repos_are_read_with_the_marks_their_property_values_hold(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    live_github_holding_api(monkeypatch, VALUES)
    live = open_live(LiveGitHub(PAT), secrets=HostSecrets())
    assert live.read(TREE)["repository"].read("acme")["api"].marks == MARKS


@respx.mock
def test_live_githubs_repo_whose_marks_cant_be_read_is_a_read_error_naming_it(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    live_github_holding_api(monkeypatch, {"treepos_owner": "org"})
    live = open_live(LiveGitHub(PAT), secrets=HostSecrets())
    with pytest.raises(ReadError, match=r"^acme's repo api's marks can't be read: "):
        live.read(TREE)["repository"].read("acme")


@respx.mock
def test_live_github_is_written_with_a_writer_for_each_type_signed_in_with_the_runners_credential(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("TREEPOS_KEY", "k-secret")
    respx.get(f"{API}/user").mock(
        return_value=httpx.Response(200, json={"id": 42, "login": "acme-treepos"})
    )
    live = open_live(LiveGitHub(PAT), secrets=HostSecrets())
    assert set(live.write()) == set(OBJECT_TYPES)


@respx.mock  # with no route, so any request fails the test
def test_a_raw_token_that_isnt_one_stops_the_run_before_any_request_never_echoing_it() -> None:
    secrets = HostSecrets(environ={"T": "ghp_abc extra"})
    match = "the raw token's environment variable holds no token"
    with pytest.raises(BootstrapError, match=match) as raised:
        open_live(LiveGitHub(TokenVariable("T")), secrets=secrets)
    said = (raised.value, raised.value.__cause__, raised.value.__context__)
    assert all("ghp_abc" not in repr(each) for each in said)


def answering(*, first_key_refused: bool) -> None:
    """GitHub's answer for the account, 401 for the first key if it's refused."""

    def answer(request: httpx.Request) -> httpx.Response:
        if request.headers["Authorization"].endswith("k1-secret") and first_key_refused:
            return httpx.Response(401, json={"message": "Bad credentials"})
        return httpx.Response(200, json={"id": 42, "login": "acme-treepos"})

    respx.get(f"{API}/user").mock(side_effect=answer)


KEYS = fine_grained_pat(["TREEPOS_KEY", "TREEPOS_KEY_2"])
KEY_VARIABLES = HostSecrets(environ={"TREEPOS_KEY": "k1-secret", "TREEPOS_KEY_2": "k2-secret"})


@respx.mock
def test_a_run_given_more_than_one_key_says_the_first_signed_in() -> None:
    answering(first_key_refused=False)
    live = open_live(LiveGitHub(KEYS), secrets=KEY_VARIABLES)
    assert live.findings == (
        Finding(Code.CREDENTIAL_KEY_SIGNED_IN, NodePath(), {"key": "key 1's variable TREEPOS_KEY"}),
    )


@respx.mock
def test_a_run_whose_first_key_didnt_authenticate_says_which_later_one_did() -> None:
    answering(first_key_refused=True)
    live = open_live(LiveGitHub(KEYS), secrets=KEY_VARIABLES)
    assert live.findings == (
        Finding(
            Code.CREDENTIAL_KEY_UNAUTHENTICATED,
            NodePath(),
            {"key": "key 2's variable TREEPOS_KEY_2"},
        ),
    )
    assert live.account == Account(42, "acme-treepos")


@respx.mock
def test_a_run_given_one_key_or_a_raw_token_has_no_finding_of_which_signed_in(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("TREEPOS_KEY", "k-secret")
    monkeypatch.setenv("TREEPOS_TEST_TOKEN", "t0k")
    respx.get(f"{API}/user").mock(return_value=httpx.Response(200, json={"id": 7, "login": "bot"}))
    one = open_live(LiveGitHub(PAT), secrets=HostSecrets())
    raw = open_live(LiveGitHub(TokenVariable("TREEPOS_TEST_TOKEN")), secrets=HostSecrets())
    assert (one.findings, raw.findings) == ((), ())
