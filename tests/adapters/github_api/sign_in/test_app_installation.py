"""Signing in as a GitHub App's installation on the org, with the first of its keys that works."""

from typing import Any

import httpx
import pytest
import respx
from tests.support.github_answers import API
from tests.support.private_key import private_key

from treepos.adapters.github_api.sign_in.app_installation import sign_in
from treepos.ports.sign_in import AppInstallation, Key, SignInError

KEYS = (
    Key(1, private_key(), "key 1's secret APP_KEY"),
    Key(2, private_key(), "key 2's secret APP_BACKUP"),
)
APP = AppInstallation(123)
BROKEN = "\n".join(["-----BEGIN RSA PRIVATE KEY-----", "c2VjcmV0", "-----END RSA PRIVATE KEY-----"])


def installation(*answers: httpx.Response, reads: httpx.Response | None = None) -> respx.Route:
    """GitHub's answers for the App's installation on acme, and for the installation's token and
    a read as it, which `reads` refuses if it's given."""
    respx.post(f"{API}/app/installations/456/access_tokens").mock(
        return_value=httpx.Response(201, json={"token": "ghs_installation", "expires_at": EXPIRES})
    )
    respx.get(f"{API}/installation/repositories").mock(
        return_value=reads or httpx.Response(200, json={"total_count": 0, "repositories": []})
    )
    return respx.get(f"{API}/orgs/acme/installation").mock(side_effect=list(answers))


EXPIRES = "2099-01-01T00:00:00Z"


FOUND = httpx.Response(200, json={"id": 456})
UNAUTHENTICATED = httpx.Response(401, json={"message": "A JSON web token could not be decoded"})


@respx.mock
def test_the_app_finds_its_installation_on_the_org_signing_its_jwt_with_the_first_key() -> None:
    route = installation(FOUND)
    signed = sign_in(APP, "acme", KEYS)
    assert signed.identity is None  # an App is no account in the org
    assert route.calls.last.request.headers["Authorization"].startswith("Bearer ")
    read = respx.routes[1].calls.last.request  # the read as the installation, with its token
    assert read.headers["Authorization"].endswith("ghs_installation")


@respx.mock
def test_the_next_key_is_tried_once_github_says_one_doesnt_authenticate() -> None:
    route = installation(UNAUTHENTICATED, FOUND)
    sign_in(APP, "acme", KEYS)
    assert route.call_count == 2
    calls: list[Any] = list(route.calls)
    first, then = (call.request.headers["Authorization"] for call in calls)
    assert first != then  # the next key's own JWT, never the first's again


@respx.mock
def test_any_other_failure_stops_the_run_never_trying_the_next_key() -> None:
    route = installation(httpx.Response(404, json={"message": "Not Found"}))
    with pytest.raises(SignInError, match="key 1 can't find the App on acme: GitHub answered"):
        sign_in(APP, "acme", KEYS)
    assert route.call_count == 1


@respx.mock
def test_a_declared_installation_must_be_the_one_found() -> None:
    installation(FOUND)
    with pytest.raises(SignInError, match="installation on acme is 456, not the credential's 9"):
        sign_in(AppInstallation(123, 9), "acme", KEYS)


@respx.mock
def test_no_key_working_stops_the_run() -> None:
    installation(UNAUTHENTICATED, UNAUTHENTICATED)
    with pytest.raises(SignInError, match="no key of the credential signs in as App 123"):
        sign_in(APP, "acme", KEYS)


@respx.mock
@pytest.mark.parametrize("key", ["ghp_not-a-key", BROKEN], ids=["no pem", "a pem of no key"])
def test_a_secret_holding_no_key_an_app_signs_with_stops_the_run_never_quoting_it(key: str) -> None:
    route = installation(FOUND)
    with pytest.raises(SignInError, match="APP_KEY holds no private key an App signs") as raised:
        sign_in(APP, "acme", [Key(1, key, "key 1's secret APP_KEY")])
    assert "ghp_not-a-key" not in str(raised.value)
    assert "c2VjcmV0" not in str(raised.value)
    assert not route.called


@respx.mock
def test_an_app_that_cant_sign_in_as_its_installation_stops_the_run_at_sign_in() -> None:
    installation(
        FOUND, reads=httpx.Response(403, json={"message": "This installation is suspended"})
    )
    with pytest.raises(SignInError, match="can't sign in as its installation on acme: GitHub"):
        sign_in(APP, "acme", KEYS)
