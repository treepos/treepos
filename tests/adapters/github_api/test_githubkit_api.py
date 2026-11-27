"""The client protocol over githubkit, against GitHub's REST API replayed with respx.

The responses are written from GitHub's published schema, the one githubkit is generated from,
until a sandbox org's run records real ones. Each test checks the requests the adapter sends and
how it reads what comes back.
"""

import json
from typing import Any

import httpx
import pytest
import respx

from treepos.adapters.github_api.api import ApiError, TeamData
from treepos.adapters.github_api.githubkit_api import GithubkitApi, client

API = "https://api.github.com"


def team(id: int, slug: str, *, parent: dict[str, Any] | None = None) -> dict[str, Any]:
    """A team as the list endpoint gives it, with every field its schema requires."""
    url = f"{API}/organizations/1/team/{id}"
    return {
        "id": id,
        "node_id": f"T_{id}",
        "url": url,
        "html_url": f"https://github.com/orgs/acme/teams/{slug}",
        "members_url": f"{url}/members{{/member}}",
        "repositories_url": f"{url}/repos",
        "name": slug.title(),
        "slug": slug,
        "description": None,
        "privacy": "closed",
        "permission": "pull",
        "type": "organization",
        "parent": parent,
    }


@pytest.fixture
def api() -> GithubkitApi:
    return GithubkitApi(client("token"))


@respx.mock
def test_every_page_of_an_orgs_teams_is_read_each_parent_by_slug(api: GithubkitApi) -> None:
    eng = team(1, "eng")
    respx.get(f"{API}/orgs/acme/teams", params={"per_page": "100"}).mock(
        side_effect=[
            httpx.Response(
                200,
                json=[eng],
                headers={"Link": f'<{API}/orgs/acme/teams?per_page=100&page=2>; rel="next"'},
            ),
            httpx.Response(200, json=[team(2, "devs", parent=eng)]),
        ]
    )
    assert api.teams("acme") == [
        TeamData(1, "Eng", "eng", "closed", None),
        TeamData(2, "Devs", "devs", "closed", "eng"),
    ]


@respx.mock
def test_an_error_github_answers_is_an_api_error_with_its_status_and_message(
    api: GithubkitApi,
) -> None:
    respx.get(f"{API}/orgs/acme/teams").mock(
        return_value=httpx.Response(404, json={"message": "Not Found"})
    )
    with pytest.raises(ApiError, match="GitHub answered 404: Not Found") as raised:
        api.teams("acme")
    assert raised.value.status == 404


@respx.mock
def test_a_call_that_never_got_an_answer_is_an_api_error_with_no_status(api: GithubkitApi) -> None:
    respx.get(f"{API}/orgs/acme/teams").mock(side_effect=httpx.ConnectError("refused"))
    with pytest.raises(ApiError, match="answer never came") as raised:
        api.teams("acme")
    assert raised.value.status is None


@respx.mock
def test_a_team_is_created_with_its_name_privacy_and_parents_id(api: GithubkitApi) -> None:
    created = respx.post(f"{API}/orgs/acme/teams").mock(return_value=httpx.Response(201, json={}))
    api.create_team("acme", name="devs", privacy="closed", parent_id=1)
    sent = json.loads(created.calls.last.request.content)
    assert sent == {"name": "devs", "privacy": "closed", "parent_team_id": 1}


@respx.mock
def test_a_team_with_no_parent_is_created_without_one(api: GithubkitApi) -> None:
    created = respx.post(f"{API}/orgs/acme/teams").mock(return_value=httpx.Response(201, json={}))
    api.create_team("acme", name="eng", privacy="secret", parent_id=None)
    assert json.loads(created.calls.last.request.content) == {"name": "eng", "privacy": "secret"}


@respx.mock
def test_an_update_sends_only_what_changes_and_clears_a_parent_with_null(api: GithubkitApi) -> None:
    updated = respx.patch(f"{API}/orgs/acme/teams/devs").mock(
        return_value=httpx.Response(200, json={})
    )
    api.update_team("acme", "devs", {"name": "Developers", "parent_team_id": None})
    sent = json.loads(updated.calls.last.request.content)
    assert sent == {"name": "Developers", "parent_team_id": None}


@respx.mock
def test_a_team_is_deleted_by_slug(api: GithubkitApi) -> None:
    deleted = respx.delete(f"{API}/orgs/acme/teams/devs").mock(return_value=httpx.Response(204))
    api.delete_team("acme", "devs")
    assert deleted.called


@respx.mock
def test_a_teams_id_is_read_by_its_slug(api: GithubkitApi) -> None:
    respx.get(f"{API}/orgs/acme/teams/eng").mock(return_value=httpx.Response(200, json={"id": 7}))
    assert api.team_id("acme", "eng") == 7


def test_the_client_keeps_no_http_cache_so_each_read_asks_github_afresh() -> None:
    # GitHub marks some answers cacheable for a minute; apply's re-read must never get one.
    assert client("token").config.http_cache is False


@respx.mock
def test_a_write_github_answered_with_a_server_error_is_never_sent_again(api: GithubkitApi) -> None:
    created = respx.post(f"{API}/orgs/acme/teams").mock(return_value=httpx.Response(502))
    with pytest.raises(ApiError, match="502"):
        api.create_team("acme", name="devs", privacy="closed", parent_id=None)
    assert created.call_count == 1


@respx.mock
def test_the_signed_in_account_is_read_by_its_id(api: GithubkitApi) -> None:
    respx.get(f"{API}/user").mock(return_value=httpx.Response(200, json={"id": 7, "login": "bot"}))
    assert api.identity() == 7


@respx.mock
def test_an_answer_naming_no_account_id_is_an_api_error(api: GithubkitApi) -> None:
    respx.get(f"{API}/user").mock(return_value=httpx.Response(200, json={"login": "bot"}))
    with pytest.raises(ApiError, match="names no ID"):
        api.identity()
