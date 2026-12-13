"""The runner's credential, as the run's settings give it, signed in with for the top org, or the
run stops saying why."""

import httpx
import pytest
import respx
from tests.support.github_answers import API, user
from tests.support.private_key import private_key

from treepos.adapters.host.secrets import HostSecrets
from treepos.pipeline.credential import app_installation, fine_grained_pat
from treepos.pipeline.errors import BootstrapError
from treepos.pipeline.sign_in.runner_credential import signed_in
from treepos.ports.sign_in import Account

PAT = fine_grained_pat("bot", ["KEY"])


@respx.mock
def test_a_fine_grained_pat_signs_in_as_its_account() -> None:
    respx.get(f"{API}/user").mock(return_value=httpx.Response(200, json=user(42, "bot")))
    signed = signed_in(PAT, "acme", HostSecrets(environ={"KEY": "k-secret"}))
    assert signed.identity == Account(42, "bot")


@respx.mock
def test_an_app_signs_in_as_its_installation_on_the_top_org() -> None:
    found = respx.get(f"{API}/orgs/acme/installation").mock(
        return_value=httpx.Response(200, json={"id": 456})
    )
    respx.post(f"{API}/app/installations/456/access_tokens").mock(
        return_value=httpx.Response(201, json={"token": "t", "expires_at": "2099-01-01T00:00:00Z"})
    )
    respx.get(f"{API}/installation/repositories").mock(
        return_value=httpx.Response(200, json={"total_count": 0, "repositories": []})
    )
    app = app_installation(123, None, ["APP_KEY"])
    signed = signed_in(app, "acme", HostSecrets(environ={"APP_KEY": private_key()}))
    assert (found.called, signed.identity) == (True, None)


@respx.mock
def test_a_key_that_cant_sign_in_stops_the_run_saying_why() -> None:
    respx.get(f"{API}/user").mock(return_value=httpx.Response(200, json=user(7, "someone")))
    match = "key 1 signs in as someone, not the credential's account, bot"
    with pytest.raises(BootstrapError, match=match):
        signed_in(PAT, "acme", HostSecrets(environ={"KEY": "k-secret"}))


def test_a_keys_variable_that_isnt_set_stops_the_run_naming_it() -> None:
    with pytest.raises(BootstrapError, match="key 1's variable KEY isn't set"):
        signed_in(PAT, "acme", HostSecrets(environ={}))
