"""How a call to GitHub fails and is tried again, whichever kind's client makes it."""

import httpx
import pytest
import respx
from tests.support.github_answers import (
    API,
)
from tests.support.githubkit_client import ORG_REPOS, quick_transport
from tests.support.private_key import private_key
from tests.support.retrying import quick

from treepos.adapters.github_api.api.errors import ApiError
from treepos.adapters.github_api.githubkit_api.clients import app_client
from treepos.adapters.github_api.githubkit_api.organization import OrgClient
from treepos.adapters.github_api.githubkit_api.repos import ReposClient
from treepos.adapters.github_api.githubkit_api.session import SessionClient
from treepos.adapters.github_api.githubkit_api.teams import TeamsClient
from treepos.adapters.github_api.githubkit_api.transport import Transport


@pytest.fixture
def transport() -> Transport:
    return quick_transport()


@respx.mock
def test_an_error_github_answers_is_an_api_error_with_its_status_and_message(
    transport: Transport,
) -> None:
    respx.get(f"{API}/orgs/acme/teams").mock(
        return_value=httpx.Response(404, json={"message": "Not Found"})
    )
    with pytest.raises(ApiError, match="GitHub answered 404: Not Found") as raised:
        TeamsClient(transport).teams("acme")
    assert raised.value.status == 404


@respx.mock
def test_an_error_says_each_reason_github_gives_beside_its_message(transport: Transport) -> None:
    errors = [
        {"resource": "Team", "code": "custom", "message": "a nested team can't be secret"},
        {"resource": "Team", "field": "name", "code": "already_exists"},
        "something else",
    ]
    respx.get(f"{API}/orgs/acme/teams").mock(
        return_value=httpx.Response(422, json={"message": "Validation Failed", "errors": errors})
    )
    with pytest.raises(ApiError) as raised:
        TeamsClient(transport).teams("acme")
    said = str(raised.value)
    assert said.startswith("GitHub answered 422: Validation Failed")
    for reason in ("a nested team can't be secret", "name already_exists", "something else"):
        assert reason in said


def _answered(status: int, message: str, **headers: str) -> httpx.Response:
    return httpx.Response(status, json={"message": message}, headers=headers)


@respx.mock
def test_a_refusal_says_the_permissions_github_says_the_call_needs_by_its_names(
    transport: Transport,
) -> None:
    accepted = "pull_requests=write,contents = read; issues=read"
    respx.get(f"{API}/orgs/acme/teams").mock(
        return_value=_answered(
            403, "Resource not accessible", **{"X-Accepted-GitHub-Permissions": accepted}
        )
    )
    with pytest.raises(ApiError) as raised:
        TeamsClient(transport).teams("acme")
    assert str(raised.value) == (
        "GitHub answered 403: Resource not accessible (the call needs"
        " pull_requests=write and contents=read or issues=read)"
    )


@pytest.mark.parametrize(
    ("status", "headers"),
    [
        (403, {}),
        (403, {"X-Accepted-GitHub-Permissions": " ; "}),
        (422, {"X-Accepted-GitHub-Permissions": "contents=read"}),
    ],
    ids=["no header", "naming none", "not a refusal"],
)
@respx.mock
def test_any_other_answer_says_only_what_github_answered(
    transport: Transport, status: int, headers: dict[str, str]
) -> None:
    respx.get(f"{API}/orgs/acme/teams").mock(return_value=_answered(status, "No", **headers))
    with pytest.raises(ApiError) as raised:
        TeamsClient(transport).teams("acme")
    assert str(raised.value) == f"GitHub answered {status}: No"


@respx.mock
def test_a_call_that_never_got_an_answer_is_an_api_error_with_no_status(
    transport: Transport,
) -> None:
    respx.get(f"{API}/orgs/acme/teams").mock(side_effect=httpx.ConnectError("refused"))
    with pytest.raises(ApiError, match="answer never came") as raised:
        TeamsClient(transport).teams("acme")
    assert (raised.value.status, raised.value.retried) == (None, True)


@respx.mock
def test_a_read_github_answers_5xx_is_tried_again_until_it_answers(transport: Transport) -> None:
    route = respx.get(f"{API}/orgs/acme/teams").mock(
        side_effect=[httpx.Response(503), httpx.Response(200, json=[])]
    )
    assert TeamsClient(transport).teams("acme") == []
    assert route.call_count == 2


@respx.mock
def test_a_create_github_answers_5xx_is_tried_again_until_it_answers(transport: Transport) -> None:
    route = respx.post(f"{API}/orgs/acme/teams").mock(
        side_effect=[httpx.Response(503), httpx.Response(201, json={})]
    )
    TeamsClient(transport).create_team("acme", name="devs", privacy="closed", parent_id=None)
    assert route.call_count == 2


@respx.mock
def test_a_create_whose_answer_was_lost_then_refused_says_it_may_have_been_made(
    transport: Transport,
) -> None:
    taken = httpx.Response(422, json={"message": "Validation Failed"})
    route = respx.post(ORG_REPOS).mock(
        side_effect=[httpx.RemoteProtocolError("peer closed connection"), taken]
    )
    with pytest.raises(ApiError, match="422") as raised:
        ReposClient(transport).create_repo("acme", name="api", visibility="private", properties={})
    assert (route.call_count, raised.value.retried) == (2, True)


@respx.mock
def test_a_rate_limit_too_long_to_wait_out_says_when_it_resets(transport: Transport) -> None:
    limited = httpx.Response(403, headers={"retry-after": "3600"}, json={"message": "slow down"})
    route = respx.get(f"{API}/orgs/acme/teams").mock(return_value=limited)
    with pytest.raises(ApiError, match=r"rate limited it until \d\d:\d\d:\d\d UTC: slow down"):
        TeamsClient(transport).teams("acme")
    assert route.call_count == 1


def as_installation(installation: int) -> Transport:
    """An installation's client."""
    return Transport(app_client(123, private_key(), installation, retrying=quick()))


def token(installation: int) -> str:
    return f"{API}/app/installations/{installation}/access_tokens"


MINTED = httpx.Response(201, json={"token": "t", "expires_at": "2099-01-01T00:00:00Z"})


@respx.mock
def test_a_refusal_of_an_installation_token_is_github_s_answer_to_it() -> None:
    refused = httpx.Response(403, json={"message": "the App is suspended"})
    respx.post(token(901)).mock(return_value=refused)
    with pytest.raises(ApiError, match="GitHub answered 403: the App is suspended") as raised:
        SessionClient(as_installation(901)).installation_reads()
    assert raised.value.status == 403


@respx.mock
def test_a_delete_tried_again_only_for_its_token_isnt_one_github_may_have_carried_out() -> None:
    respx.post(token(902)).mock(side_effect=[httpx.Response(502), MINTED])
    respx.delete(f"{API}/orgs/acme/teams/devs").mock(return_value=httpx.Response(404))
    with pytest.raises(ApiError, match="404") as raised:
        TeamsClient(as_installation(902)).delete_team("acme", "devs")
    assert raised.value.retried is False


@respx.mock
def test_a_request_githubkit_refuses_before_sending_it_is_an_api_error(
    transport: Transport,
) -> None:
    with pytest.raises(ApiError, match="takes no 'maintain' for default_repository_permission"):
        OrgClient(transport).update_org("acme", {"default_repository_permission": "maintain"})
