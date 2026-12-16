"""Signing in with one of a fine-grained PAT's keys, as its own account."""

from collections.abc import Mapping

import httpx
import pytest
import respx
from tests.support.github_answers import API, user

from treepos.adapters.github_api.sign_in.fine_grained_pat import sign_in
from treepos.ports.sign_in import Account, FineGrainedPat, Key, SignInError, Unauthenticated

KEY = Key(1, "k1-secret", "key 1's secret KEY_ONE")
ME_AS = FineGrainedPat()


def answers(by_key: Mapping[str, httpx.Response]) -> respx.Route:
    """GitHub's answer for the signed-in account, by the key the request carries."""

    def answer(request: httpx.Request) -> httpx.Response:
        key = request.headers["Authorization"].split()[-1]
        return by_key[key]

    return respx.get(f"{API}/user").mock(side_effect=answer)


ME = httpx.Response(200, json=user(42, "acme-treepos"))
UNAUTHENTICATED = httpx.Response(401, json={"message": "Bad credentials"})


@respx.mock
def test_a_key_signs_in_as_the_account_whose_id_comes_with_it() -> None:
    route = answers({"k1-secret": ME})
    assert sign_in(ME_AS, KEY).identity == Account(42, "acme-treepos")
    assert route.call_count == 1


@respx.mock
def test_it_signs_in_as_whichever_account_the_key_belongs_to() -> None:
    answers({"k1-secret": httpx.Response(200, json=user(7, "someone"))})
    assert sign_in(ME_AS, KEY).identity == Account(7, "someone")


@respx.mock
def test_a_key_github_refuses_as_unauthenticated_says_so() -> None:
    answers({"k1-secret": UNAUTHENTICATED})
    with pytest.raises(Unauthenticated, match="key 1 doesn't authenticate"):
        sign_in(ME_AS, KEY)


@respx.mock
def test_any_other_failure_is_a_plain_sign_in_error() -> None:
    answers({"k1-secret": httpx.Response(403, json={"message": "Forbidden"})})
    with pytest.raises(SignInError, match="key 1 can't sign in: GitHub answered 403") as raised:
        sign_in(ME_AS, KEY)
    assert not isinstance(raised.value, Unauthenticated)


@respx.mock
def test_a_key_that_isnt_a_token_is_refused_before_github_is_asked_never_quoting_it() -> None:
    route = answers({})
    with pytest.raises(SignInError, match="KEY_ONE holds no token: a token is one line") as raised:
        sign_in(ME_AS, Key(1, "k1 secret", "key 1's secret KEY_ONE"))
    assert "k1 secret" not in str(raised.value)
    assert not route.called
