"""A team made, changed and deleted."""

import httpx
import pytest
import respx
from tests.support.github_answers import (
    API,
)
from tests.support.githubkit_client import quick_transport, sent

from treepos.adapters.github_api.githubkit_api.teams import TeamsClient


@pytest.fixture
def api() -> TeamsClient:
    return TeamsClient(quick_transport())


@respx.mock
def test_a_team_is_created_with_its_name_privacy_and_parents_id(api: TeamsClient) -> None:
    created = respx.post(f"{API}/orgs/acme/teams").mock(return_value=httpx.Response(201, json={}))
    api.create_team("acme", name="devs", privacy="closed", parent_id=1)
    assert sent(created) == {"name": "devs", "privacy": "closed", "parent_team_id": 1}


@respx.mock
def test_a_team_with_no_parent_is_created_without_one(api: TeamsClient) -> None:
    created = respx.post(f"{API}/orgs/acme/teams").mock(return_value=httpx.Response(201, json={}))
    api.create_team("acme", name="eng", privacy="secret", parent_id=None)
    assert sent(created) == {"name": "eng", "privacy": "secret"}


@respx.mock
def test_an_update_sends_only_what_changes_and_clears_a_parent_with_null(api: TeamsClient) -> None:
    updated = respx.patch(f"{API}/orgs/acme/teams/devs").mock(
        return_value=httpx.Response(200, json={})
    )
    api.update_team("acme", "devs", {"name": "Developers", "parent_team_id": None})
    assert sent(updated) == {"name": "Developers", "parent_team_id": None}


@respx.mock
def test_a_team_is_deleted_by_slug(api: TeamsClient) -> None:
    deleted = respx.delete(f"{API}/orgs/acme/teams/devs").mock(return_value=httpx.Response(204))
    api.delete_team("acme", "devs")
    assert deleted.called
