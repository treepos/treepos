"""Signing in with a credential, as its kind says, each client retrying as the run's policy says."""

import httpx
import pytest
import respx
from tests.support.github_answers import API, user
from tests.support.private_key import private_key
from tests.support.retrying import quick

from treepos.adapters.github_api.sign_in.credential import sign_in
from treepos.ports.sign_in import AppInstallation, FineGrainedPat, Key


@respx.mock
def test_a_fine_grained_pat_signs_in_with_a_client_retrying_as_the_runs_policy() -> None:
    respx.get(f"{API}/user").mock(
        side_effect=[httpx.Response(502), httpx.Response(200, json=user(42, "bot"))]
    )
    policy = quick()
    sign_in(FineGrainedPat("bot"), "acme", [Key(1, "ghp_secret", "key 1")], policy)
    assert policy.spent == pytest.approx(0.001)  # waited once, before trying again


@respx.mock
def test_an_app_signs_in_on_the_runs_org_each_client_retrying_as_the_runs_policy() -> None:
    respx.get(f"{API}/orgs/acme/installation").mock(
        side_effect=[httpx.Response(503), httpx.Response(200, json={"id": 458})]
    )
    respx.post(f"{API}/app/installations/458/access_tokens").mock(
        side_effect=[
            httpx.Response(502),
            httpx.Response(201, json={"token": "t", "expires_at": "2099-01-01T00:00:00Z"}),
        ]
    )
    respx.get(f"{API}/installation/repositories").mock(
        return_value=httpx.Response(200, json={"total_count": 0, "repositories": []})
    )
    policy = quick()  # an installation of its own, whose token githubkit hasn't cached
    sign_in(AppInstallation(123), "acme", [Key(1, private_key(), "key 1")], policy)
    assert policy.spent == pytest.approx(0.002)  # the App's client waited once, the installation's
