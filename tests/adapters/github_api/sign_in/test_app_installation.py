"""Signing in as a GitHub App's installation, the one the credential names, with one of its
keys."""

from typing import Any

import httpx
import pytest
import respx
from tests.support.github_answers import API
from tests.support.private_key import private_key

from treepos.adapters.github_api.sign_in.app_installation import sign_in
from treepos.ports.sign_in import AppInstallation, Key, SignInError, Unauthenticated

KEY = Key(1, private_key(), "key 1's secret APP_KEY")
APP = AppInstallation(123, 456)
BROKEN = "\n".join(["-----BEGIN RSA PRIVATE KEY-----", "c2VjcmV0", "-----END RSA PRIVATE KEY-----"])
EXPIRES = "2099-01-01T00:00:00Z"
TOKEN = httpx.Response(201, json={"token": "ghs_installation", "expires_at": EXPIRES})
UNAUTHENTICATED = httpx.Response(401, json={"message": "A JSON web token could not be decoded"})


def installation(*tokens: httpx.Response, reads: httpx.Response | None = None) -> respx.Route:
    """GitHub's answers for installation 456's token, each in turn, and for a read as it, which
    `reads` refuses if it's given."""
    respx.get(f"{API}/installation/repositories").mock(
        return_value=reads or httpx.Response(200, json={"total_count": 0, "repositories": []})
    )
    return respx.post(f"{API}/app/installations/456/access_tokens").mock(side_effect=list(tokens))


@respx.mock
def test_the_app_takes_its_installations_token_with_a_jwt_signed_with_the_key() -> None:
    route = installation(TOKEN)
    signed = sign_in(APP, KEY)
    assert signed.identity is None  # an App is no account in the org
    assert route.calls.last.request.headers["Authorization"].startswith("Bearer ")
    read = respx.routes[0].calls.last.request  # the read as the installation, with its token
    assert read.headers["Authorization"].endswith("ghs_installation")


@respx.mock
def test_no_org_is_asked_which_installation_the_app_has() -> None:
    installation(TOKEN)
    sign_in(APP, KEY)
    calls: list[Any] = list(respx.calls)
    assert all("/orgs/" not in str(call.request.url) for call in calls)


@respx.mock
def test_a_key_github_refuses_as_unauthenticated_says_so() -> None:
    installation(UNAUTHENTICATED)
    with pytest.raises(Unauthenticated, match="key 1 doesn't authenticate as App 123"):
        sign_in(APP, KEY)


@respx.mock
def test_any_other_failure_is_a_plain_sign_in_error() -> None:
    installation(httpx.Response(404, json={"message": "Not Found"}))
    match = "key 1 can't sign in as App 123's installation 456: GitHub answered 404"
    with pytest.raises(SignInError, match=match) as raised:
        sign_in(APP, KEY)
    assert not isinstance(raised.value, Unauthenticated)


@respx.mock
@pytest.mark.parametrize("key", ["ghp_not-a-key", BROKEN], ids=["no pem", "a pem of no key"])
def test_a_secret_holding_no_key_an_app_signs_with_stops_the_run_never_quoting_it(key: str) -> None:
    route = installation(TOKEN)
    with pytest.raises(SignInError, match="APP_KEY holds no private key an App signs") as raised:
        sign_in(APP, Key(1, key, "key 1's secret APP_KEY"))
    assert "ghp_not-a-key" not in str(raised.value)
    assert "c2VjcmV0" not in str(raised.value)
    assert not route.called


@respx.mock
def test_an_app_that_cant_read_as_its_installation_stops_the_run_at_sign_in() -> None:
    suspended = httpx.Response(403, json={"message": "This installation is suspended"})
    installation(TOKEN, reads=suspended)
    with pytest.raises(SignInError, match="can't sign in as App 123's installation 456: GitHub"):
        sign_in(APP, KEY)
