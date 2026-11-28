"""Signing in with a fine-grained PAT: the first key that authenticates, as the declared account."""

from collections.abc import Mapping

import httpx
import pytest
import respx
from tests.support.github_answers import API, user
from tests.support.walk import built, written

from treepos.adapters.github_api.api import Account
from treepos.core.paths import FieldPath
from treepos.framework.built import Built
from treepos.pipeline.errors import BootstrapError
from treepos.pipeline.sign_in.fine_grained_pat import sign_in

ENVIRON = {"KEY_ONE": "k1-secret", "KEY_TWO": "k2-secret"}


def credential(
    account: str = "acme-treepos", secrets: tuple[str, ...] = ("KEY_ONE", "KEY_TWO")
) -> Built:
    keys = [{"from": written("runner_secret/environment_secret", secret=s)} for s in secrets]
    top = written(
        "organization", "acme", github={"login": "acme", "owners": ["will"]}, break_glass=["will"]
    )
    pat = written("credential/fine_grained_pat", keys=keys, account=account)
    runner, findings = built(
        written("runner", "acme-runner", tree="812044", top=top, credential=pat)
    )
    assert findings == []
    assert runner is not None
    held = runner.child(FieldPath(("credential",)))
    assert held is not None
    return held


def answers(by_key: Mapping[str, httpx.Response]) -> respx.Route:
    """GitHub's answer for the signed-in account, by the key the request carries."""

    def answer(request: httpx.Request) -> httpx.Response:
        key = request.headers["Authorization"].split()[-1]
        return by_key[key]

    return respx.get(f"{API}/user").mock(side_effect=answer)


ME = httpx.Response(200, json=user(42, "acme-treepos"))
UNAUTHENTICATED = httpx.Response(401, json={"message": "Bad credentials"})


@respx.mock
def test_the_first_key_signs_in_as_the_account_whose_id_comes_with_it() -> None:
    route = answers({"k1-secret": ME})
    assert sign_in(credential(), ENVIRON).identity == Account(42, "acme-treepos")
    assert route.call_count == 1


@respx.mock
def test_the_next_key_is_tried_once_github_says_one_doesnt_authenticate() -> None:
    answers({"k1-secret": UNAUTHENTICATED, "k2-secret": ME})
    assert sign_in(credential(), ENVIRON).identity == Account(42, "acme-treepos")


@respx.mock
def test_any_other_failure_stops_the_run_never_trying_the_next_key() -> None:
    route = answers({"k1-secret": httpx.Response(403, json={"message": "Forbidden"})})
    with pytest.raises(BootstrapError, match="key 1 can't sign in: GitHub answered 403"):
        sign_in(credential(), ENVIRON)
    assert route.call_count == 1


@respx.mock
def test_a_key_signing_in_as_anyone_else_stops_the_run_never_naming_the_key() -> None:
    answers({"k1-secret": httpx.Response(200, json=user(7, "someone"))})
    with pytest.raises(BootstrapError, match="key 1 signs in as someone, not") as raised:
        sign_in(credential(), ENVIRON)
    assert "k1-secret" not in str(raised.value)


@respx.mock
def test_the_account_is_compared_as_github_compares_logins_ignoring_case() -> None:
    answers({"k1-secret": ME})
    assert sign_in(credential(account="Acme-Treepos"), ENVIRON).identity == Account(
        42, "acme-treepos"
    )


@respx.mock
def test_no_key_authenticating_stops_the_run() -> None:
    answers({"k1-secret": UNAUTHENTICATED, "k2-secret": UNAUTHENTICATED})
    with pytest.raises(BootstrapError, match="no key of the credential signs in as acme-treepos"):
        sign_in(credential(), ENVIRON)


def test_a_keys_secret_the_job_lacks_stops_the_run_naming_the_secret() -> None:
    with pytest.raises(BootstrapError, match="key 1's secret KEY_ONE isn't set in the job"):
        sign_in(credential(), {})
