"""Live GitHub, signed in: the GitHub adapter's one entry."""

import httpx
import pytest
import respx
from tests.support.github_answers import API, repository, user
from tests.support.githubkit_client import ORG_REPOS
from tests.support.private_key import private_key
from tests.support.retrying import quick

from treepos.adapters.github_api.opened import signed_in, with_token
from treepos.ports.sign_in import Account, AppInstallation, FineGrainedPat, Key, SignInError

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
    github = signed_in(FineGrainedPat("bot"), "acme", [Key(1, TOKEN, "key 1")])
    assert github.identity == Account(42, "bot")
    assert set(github.readers(none_managed)) == set(github.writers())


@respx.mock
def test_every_client_an_app_signs_in_with_retries_as_one_policy() -> None:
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
    signed_in(AppInstallation(123), "acme", [Key(1, private_key(), "key 1")], retrying=policy)
    assert policy.spent == pytest.approx(0.002)  # the App's client waited once, the installation's
