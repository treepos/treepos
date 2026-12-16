"""Live GitHub, signed in: the GitHub adapter's one entry."""

import httpx
import pytest
import respx
from tests.support.github_answers import API, repository, user
from tests.support.githubkit_client import ORG_REPOS
from tests.support.retrying import quick

from treepos.adapters.github_api.opened import signing_in, with_token
from treepos.ports.sign_in import Account, FineGrainedPat, Key, SignInError, Unauthenticated

TOKEN = "ghp_0123456789abcdef"  # shaped as a token is, to show it's never echoed


def none_managed(type_name: str, repo: object) -> bool:
    return False


@respx.mock
def test_a_raw_token_signs_in_as_its_account_and_reads_with_it() -> None:
    respx.get(f"{API}/user").mock(return_value=httpx.Response(200, json=user(7, "bot")))
    teams = respx.get(f"{API}/orgs/acme/teams").mock(return_value=httpx.Response(200, json=[]))
    github = with_token(f"{TOKEN}\n", "the file")
    github.readers(none_managed)["team"].read("acme")
    assert github.identity == Account(7, "bot")
    assert teams.calls.last.request.headers["Authorization"].endswith(TOKEN)


@respx.mock  # with no route, so any request fails the test
@pytest.mark.parametrize("text", ["", f"{TOKEN} extra", f"{TOKEN}\nsecond", f"{TOKEN}\x07"])
def test_text_that_isnt_a_token_is_refused_before_any_request_never_echoed(text: str) -> None:
    with pytest.raises(SignInError, match="the file holds no token") as raised:
        with_token(text, "the file")
    assert TOKEN not in str(raised.value)


@respx.mock
def test_a_raw_token_whose_account_cant_be_read_cant_sign_in() -> None:
    respx.get(f"{API}/user").mock(return_value=httpx.Response(401, json={"message": "Bad"}))
    with pytest.raises(SignInError, match="the token's account can't be read: GitHub answered 401"):
        with_token(TOKEN, "the file")


@respx.mock
def test_each_repo_is_read_alone_once_for_all_that_reads_it() -> None:
    respx.get(f"{API}/user").mock(return_value=httpx.Response(200, json=user(7, "bot")))
    respx.get(ORG_REPOS).mock(
        return_value=httpx.Response(200, json=[repository(9, "api", topics=[])])
    )
    respx.get(f"{API}/orgs/acme/properties/values").mock(return_value=httpx.Response(200, json=[]))
    answer = repository(9, "api", topics=[], custom_properties={})
    alone = respx.get(f"{API}/repos/acme/api").mock(return_value=httpx.Response(200, json=answer))
    github = with_token(TOKEN, "the file")
    for _ in range(2):  # as plan reads, once for each compile
        github.readers(lambda type_name, repo: True)["repository"].read("acme")
    assert alone.call_count == 1


@respx.mock
def test_a_credential_signs_in_as_its_account_with_a_reader_and_writer_of_each_type() -> None:
    respx.get(f"{API}/user").mock(return_value=httpx.Response(200, json=user(42, "bot")))
    github = signing_in(FineGrainedPat())(Key(1, TOKEN, "key 1"))
    assert github.identity == Account(42, "bot")
    assert set(github.readers(none_managed)) == set(github.writers())


@respx.mock
def test_a_credential_signs_in_retrying_as_the_policy_its_given() -> None:
    respx.get(f"{API}/user").mock(
        side_effect=[httpx.Response(502), httpx.Response(200, json=user(42, "bot"))]
    )
    policy = quick()
    signing_in(FineGrainedPat(), retrying=policy)(Key(1, TOKEN, "key 1"))
    assert policy.spent == pytest.approx(0.001)  # waited once, before trying again


@respx.mock
def test_every_key_tried_retries_within_one_budget() -> None:
    bad = httpx.Response(401, json={"message": "Bad credentials"})
    respx.get(f"{API}/user").mock(
        side_effect=[
            httpx.Response(502),
            bad,
            httpx.Response(502),
            httpx.Response(200, json=user(42, "bot")),
        ]
    )
    policy = quick()
    sign_in = signing_in(FineGrainedPat(), retrying=policy)
    with pytest.raises(Unauthenticated):
        sign_in(Key(1, TOKEN, "key 1"))
    sign_in(Key(2, TOKEN, "key 2"))
    assert policy.spent == pytest.approx(0.002)  # each key's wait, from the one budget
