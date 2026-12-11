"""The runner object's credential, signed in with as its kind says, or the run stops saying why."""

from typing import Any

import httpx
import pytest
import respx
from tests.support.github_answers import API, user
from tests.support.org import organization
from tests.support.private_key import private_key
from tests.support.retrying import quick
from tests.support.runner import app, pat
from tests.support.runner import runner as runner_object
from tests.support.walk import built, built_ok

from treepos.adapters.github_api.api.account import Account
from treepos.adapters.host.secrets import HostSecrets
from treepos.framework.built import Built
from treepos.pipeline.errors import BootstrapError
from treepos.pipeline.sign_in.runner_credential import signed_in


def runner(credential: Any = None) -> Built:
    return built_ok(runner_object(organization(), credential=credential))


@respx.mock
def test_a_fine_grained_pat_signs_in_as_its_account() -> None:
    respx.get(f"{API}/user").mock(return_value=httpx.Response(200, json=user(42, "bot")))
    signed = signed_in(runner(pat("bot", "KEY")), HostSecrets(environ={"KEY": "k-secret"}))
    assert signed.identity == Account(42, "bot")


@pytest.mark.parametrize("tree", [None, "no credential"], ids=["no runner", "no credential"])
def test_a_runner_with_no_credential_to_read_stops_the_run_saying_what_to_do(
    tree: str | None,
) -> None:
    with pytest.raises(BootstrapError, match="declares no credential that could be read"):
        signed_in(None if tree is None else runner(), HostSecrets(environ={}))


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
    signed = signed_in(runner(app(123, "APP_KEY")), HostSecrets(environ={"APP_KEY": private_key()}))
    assert (found.called, signed.identity) == (True, None)


@respx.mock
def test_every_client_an_app_signs_in_with_retries_as_the_runs_one_policy() -> None:
    respx.get(f"{API}/orgs/acme/installation").mock(
        side_effect=[httpx.Response(503), httpx.Response(200, json={"id": 457})]
    )
    respx.post(f"{API}/app/installations/457/access_tokens").mock(
        side_effect=[
            httpx.Response(502),
            httpx.Response(201, json={"token": "t", "expires_at": "2099-01-01T00:00:00Z"}),
        ]
    )
    respx.get(f"{API}/installation/repositories").mock(
        return_value=httpx.Response(200, json={"total_count": 0, "repositories": []})
    )
    policy = quick()  # an installation of its own, whose token githubkit hasn't cached
    signed_in(
        runner(app(123, "APP_KEY")),
        HostSecrets(environ={"APP_KEY": private_key()}),
        retrying=policy,
    )
    assert policy.spent == pytest.approx(0.002)  # the App's client waited once, the installation's


def test_a_runner_whose_top_couldnt_be_read_stops_the_run_with_no_org_to_sign_in_to() -> None:
    tree, _ = built(runner_object({}, credential=pat("bot", "KEY")))
    assert tree is not None
    with pytest.raises(BootstrapError, match="top org couldn't be read"):
        signed_in(tree, HostSecrets(environ={"KEY": "k-secret"}))


@respx.mock
def test_a_key_that_cant_sign_in_stops_the_run_saying_why() -> None:
    respx.get(f"{API}/user").mock(return_value=httpx.Response(200, json=user(7, "someone")))
    match = "key 1 signs in as someone, not the credential's account, bot"
    with pytest.raises(BootstrapError, match=match):
        signed_in(runner(pat("bot", "KEY")), HostSecrets(environ={"KEY": "k-secret"}))


def test_a_keys_secret_the_job_lacks_stops_the_run_naming_the_secret() -> None:
    with pytest.raises(BootstrapError, match="key 1's secret KEY isn't set in the job"):
        signed_in(runner(pat("bot", "KEY")), HostSecrets(environ={}))
