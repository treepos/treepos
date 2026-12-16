"""The runner's credential, as the run's settings give it, signed in with, or the run stops
saying why."""

import httpx
import pytest
import respx
from tests.support.github_answers import API, user
from tests.support.private_key import private_key

from treepos.adapters.host.secrets import HostSecrets
from treepos.pipeline.errors import BootstrapError
from treepos.pipeline.sign_in.credential import app_installation, fine_grained_pat
from treepos.pipeline.sign_in.runner_credential import signed_in
from treepos.ports.sign_in import Account

PAT = fine_grained_pat(["KEY"])


@respx.mock
def test_a_fine_grained_pat_signs_in_as_its_account() -> None:
    respx.get(f"{API}/user").mock(return_value=httpx.Response(200, json=user(42, "bot")))
    signed, key = signed_in(PAT, HostSecrets(environ={"KEY": "k-secret"}))
    assert (signed.identity, key.number) == (Account(42, "bot"), 1)


@respx.mock
def test_an_app_signs_in_as_the_installation_its_settings_name() -> None:
    taken = respx.post(f"{API}/app/installations/456/access_tokens").mock(
        return_value=httpx.Response(201, json={"token": "t", "expires_at": "2099-01-01T00:00:00Z"})
    )
    respx.get(f"{API}/installation/repositories").mock(
        return_value=httpx.Response(200, json={"total_count": 0, "repositories": []})
    )
    app = app_installation(123, 456, ["APP_KEY"])
    signed, _ = signed_in(app, HostSecrets(environ={"APP_KEY": private_key()}))
    assert (taken.called, signed.identity) == (True, None)


@respx.mock
def test_a_key_that_cant_sign_in_stops_the_run_saying_why() -> None:
    respx.get(f"{API}/user").mock(return_value=httpx.Response(401, json={"message": "Bad"}))
    with pytest.raises(BootstrapError, match="no key of the credential signs in"):
        signed_in(PAT, HostSecrets(environ={"KEY": "k-secret"}))


TWO = fine_grained_pat(["KEY", "KEY_2"])
BAD = httpx.Response(401, json={"message": "Bad credentials"})


def by_key(answers: dict[str, httpx.Response]) -> respx.Route:
    """GitHub's answer for the signed-in account, by the key the request carries."""

    def answer(request: httpx.Request) -> httpx.Response:
        return answers[request.headers["Authorization"].split()[-1]]

    return respx.get(f"{API}/user").mock(side_effect=answer)


@respx.mock
def test_the_next_key_is_tried_once_github_says_one_doesnt_authenticate() -> None:
    by_key({"k1": BAD, "k2": httpx.Response(200, json=user(42, "bot"))})
    _, key = signed_in(TWO, HostSecrets(environ={"KEY": "k1", "KEY_2": "k2"}))
    assert key.number == 2


@respx.mock
def test_any_other_failure_stops_the_run_never_trying_the_next_key() -> None:
    route = by_key({"k1": httpx.Response(403, json={"message": "Forbidden"})})
    with pytest.raises(BootstrapError, match="key 1 can't sign in: GitHub answered 403"):
        signed_in(TWO, HostSecrets(environ={"KEY": "k1", "KEY_2": "k2"}))
    assert route.call_count == 1


@respx.mock
def test_every_key_refused_as_unauthenticated_stops_the_run() -> None:
    by_key({"k1": BAD, "k2": BAD})
    with pytest.raises(BootstrapError, match="no key of the credential signs in"):
        signed_in(TWO, HostSecrets(environ={"KEY": "k1", "KEY_2": "k2"}))


@respx.mock
def test_a_later_keys_variable_is_read_only_once_its_reached() -> None:
    by_key({"k1": httpx.Response(200, json=user(42, "bot"))})
    _, key = signed_in(TWO, HostSecrets(environ={"KEY": "k1"}))  # KEY_2 isn't set
    assert key.number == 1


def test_a_keys_variable_that_isnt_set_stops_the_run_naming_it() -> None:
    with pytest.raises(BootstrapError, match="key 1's variable KEY isn't set"):
        signed_in(PAT, HostSecrets(environ={}))
