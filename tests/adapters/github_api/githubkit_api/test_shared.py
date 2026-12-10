"""What two kinds read: the org's teams and members, and an account's ID and login."""

import httpx
import pytest
import respx
from tests.support.github_answers import (
    API,
    team,
    user,
)
from tests.support.github_data import team_data
from tests.support.githubkit_client import quick_transport

from treepos.adapters.github_api.githubkit_api.shared import SharedClient


@pytest.fixture
def api() -> SharedClient:
    return SharedClient(quick_transport())


@respx.mock
def test_every_page_of_an_orgs_teams_is_read_each_parent_by_name(api: SharedClient) -> None:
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
        team_data("eng", name="Eng"),
        team_data("devs", id=2, name="Devs", parent="Eng"),
    ]


@respx.mock
def test_an_orgs_members_in_a_role_are_read_by_account_id_every_page(api: SharedClient) -> None:
    respx.get(f"{API}/orgs/acme/members", params={"role": "admin", "per_page": "100"}).mock(
        side_effect=[
            httpx.Response(
                200,
                json=[user(1, "will")],
                headers={
                    "Link": f'<{API}/orgs/acme/members?role=admin&per_page=100&page=2>; rel="next"'
                },
            ),
            httpx.Response(200, json=[user(2, "alice")]),
        ]
    )
    assert api.members("acme", role="admin") == [1, 2]


@respx.mock
def test_an_accounts_id_and_login_are_looked_up_each_from_the_other(api: SharedClient) -> None:
    respx.get(f"{API}/users/bob").mock(return_value=httpx.Response(200, json=user(3, "bob")))
    respx.get(f"{API}/user/3").mock(return_value=httpx.Response(200, json=user(3, "bob")))
    assert (api.account_id("bob"), api.login(3)) == (3, "bob")
