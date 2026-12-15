"""Signing in with a fine-grained PAT: the first key that authenticates, as its own account."""

from collections.abc import Mapping

import httpx
import pytest
import respx
from tests.support.github_answers import API, user

from treepos.adapters.github_api.sign_in.fine_grained_pat import sign_in
from treepos.ports.sign_in import Account, FineGrainedPat, Key, SignInError

KEYS = (
    Key(1, "k1-secret", "key 1's secret KEY_ONE"),
    Key(2, "k2-secret", "key 2's secret KEY_TWO"),
)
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
def test_the_first_key_signs_in_as_the_account_whose_id_comes_with_it() -> None:
    route = answers({"k1-secret": ME})
    signed = sign_in(ME_AS, KEYS)
    assert (signed.identity, signed.key) == (Account(42, "acme-treepos"), KEYS[0])
    assert route.call_count == 1


@respx.mock
def test_the_next_key_is_tried_once_github_says_one_doesnt_authenticate() -> None:
    answers({"k1-secret": UNAUTHENTICATED, "k2-secret": ME})
    signed = sign_in(ME_AS, KEYS)
    assert (signed.identity, signed.key) == (Account(42, "acme-treepos"), KEYS[1])


@respx.mock
def test_any_other_failure_stops_the_run_never_trying_the_next_key() -> None:
    route = answers({"k1-secret": httpx.Response(403, json={"message": "Forbidden"})})
    with pytest.raises(SignInError, match="key 1 can't sign in: GitHub answered 403"):
        sign_in(ME_AS, KEYS)
    assert route.call_count == 1


@respx.mock
def test_it_signs_in_as_whichever_account_its_first_working_key_belongs_to() -> None:
    answers({"k1-secret": httpx.Response(200, json=user(7, "someone"))})
    assert sign_in(ME_AS, KEYS).identity == Account(7, "someone")


@respx.mock
def test_no_key_authenticating_stops_the_run() -> None:
    answers({"k1-secret": UNAUTHENTICATED, "k2-secret": UNAUTHENTICATED})
    with pytest.raises(SignInError, match="no key of the credential signs in"):
        sign_in(ME_AS, KEYS)


@respx.mock
def test_a_key_that_isnt_a_token_is_refused_before_github_is_asked_never_quoting_it() -> None:
    route = answers({})
    with pytest.raises(SignInError, match="KEY_ONE holds no token: a token is one line") as raised:
        sign_in(ME_AS, [Key(1, "k1 secret", "key 1's secret KEY_ONE")])
    assert "k1 secret" not in str(raised.value)
    assert not route.called
