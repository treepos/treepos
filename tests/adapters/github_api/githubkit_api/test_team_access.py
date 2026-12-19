"""Teams' access to repos, read and changed."""

import httpx
import pytest
import respx
from tests.support.github_answers import API, team
from tests.support.githubkit_client import quick_transport, sent

from treepos.adapters.github_api.api.team_access import RepoTeamData
from treepos.adapters.github_api.githubkit_api.team_access import TeamAccessClient


@pytest.fixture
def api() -> TeamAccessClient:
    return TeamAccessClient(quick_transport())


@respx.mock
def test_a_repos_teams_are_read_by_slug_with_their_role(api: TeamAccessClient) -> None:
    respx.get(f"{API}/repos/acme/api/teams", params={"per_page": "100"}).mock(
        return_value=httpx.Response(
            200,
            json=[
                team(1, "devs") | {"permission": "maintain"},
                team(2, "ops") | {"permission": "pull"},
            ],
        )
    )
    assert api.repo_teams("acme", "api") == [
        RepoTeamData("devs", "maintain"),
        RepoTeamData("ops", "pull"),
    ]


@respx.mock
def test_a_teams_role_on_a_repo_is_set_by_the_name_given(api: TeamAccessClient) -> None:
    put = respx.put(f"{API}/orgs/acme/teams/devs/repos/acme/api").mock(
        return_value=httpx.Response(204)
    )
    api.set_team_repo("acme", "devs", "api", "push")
    assert sent(put) == {"permission": "push"}


@respx.mock
def test_a_teams_access_to_a_repo_is_removed(api: TeamAccessClient) -> None:
    deleted = respx.delete(f"{API}/orgs/acme/teams/devs/repos/acme/api").mock(
        return_value=httpx.Response(204)
    )
    api.remove_team_repo("acme", "devs", "api")
    assert deleted.called


@respx.mock
def test_the_orgs_teams_are_read_as_the_shared_client_reads_them(api: TeamAccessClient) -> None:
    respx.get(f"{API}/orgs/acme/teams").mock(
        return_value=httpx.Response(200, json=[team(1, "devs")])
    )
    assert [t.slug for t in api.teams("acme")] == ["devs"]
