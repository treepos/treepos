"""The client protocol over githubkit, against GitHub's REST API replayed with respx.

The responses are written from GitHub's published schema, the one githubkit is generated from,
until a sandbox org's run records real ones. Each test checks the requests the adapter sends and
how it reads what comes back.
"""

import base64
import json
from typing import Any

import httpx
import pytest
import respx
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec, rsa
from tests.support.github_answers import invitation, repository, user

from treepos.adapters.github_api.api import (
    Account,
    ApiError,
    FileData,
    InvitationData,
    OrgData,
    RepoData,
    TeamData,
    TeamMemberData,
)
from treepos.adapters.github_api.githubkit_api import GithubkitApi, client, signs
from treepos.github.mark_properties.definitions import Definition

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
def test_every_page_of_an_orgs_teams_is_read_each_parent_by_name(api: GithubkitApi) -> None:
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
        TeamData(2, "Devs", "devs", "closed", "Eng"),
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
def test_an_error_says_each_reason_github_gives_beside_its_message(api: GithubkitApi) -> None:
    errors = [
        {"resource": "Team", "code": "custom", "message": "a nested team can't be secret"},
        {"resource": "Team", "field": "name", "code": "already_exists"},
        "something else",
    ]
    respx.get(f"{API}/orgs/acme/teams").mock(
        return_value=httpx.Response(422, json={"message": "Validation Failed", "errors": errors})
    )
    with pytest.raises(ApiError) as raised:
        api.teams("acme")
    assert str(raised.value) == (
        "GitHub answered 422: Validation Failed: a nested team can't be secret;"
        " name already_exists; something else"
    )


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
def test_the_signed_in_account_is_read_by_its_id_and_login(api: GithubkitApi) -> None:
    respx.get(f"{API}/user").mock(return_value=httpx.Response(200, json={"id": 7, "login": "bot"}))
    assert api.identity() == Account(7, "bot")


@respx.mock
def test_an_answer_naming_no_account_id_is_an_api_error(api: GithubkitApi) -> None:
    respx.get(f"{API}/user").mock(return_value=httpx.Response(200, json={"login": "bot"}))
    with pytest.raises(ApiError, match="names no ID and login"):
        api.identity()


@respx.mock
def test_an_orgs_members_in_a_role_are_read_by_account_id_every_page(api: GithubkitApi) -> None:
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
def test_invitations_are_read_with_the_invitees_login_and_role(api: GithubkitApi) -> None:
    respx.get(f"{API}/orgs/acme/invitations", params={"per_page": "100"}).mock(
        return_value=httpx.Response(
            200, json=[invitation(50, "bob", "direct_member"), invitation(51, None, "admin")]
        )
    )
    assert api.invitations("acme") == [
        InvitationData("bob", "direct_member"),
        InvitationData(None, "admin"),
    ]


@respx.mock
def test_an_accounts_id_and_login_are_looked_up_each_from_the_other(api: GithubkitApi) -> None:
    respx.get(f"{API}/users/bob").mock(return_value=httpx.Response(200, json=user(3, "bob")))
    respx.get(f"{API}/user/3").mock(return_value=httpx.Response(200, json=user(3, "bob")))
    assert (api.account_id("bob"), api.login(3)) == (3, "bob")


@respx.mock
def test_an_invitation_names_the_invitee_by_id(api: GithubkitApi) -> None:
    sent = respx.post(f"{API}/orgs/acme/invitations").mock(
        return_value=httpx.Response(201, json=invitation(52, "alice", "direct_member"))
    )
    api.invite("acme", 2, role="direct_member")
    assert json.loads(sent.calls.last.request.content) == {"invitee_id": 2, "role": "direct_member"}


@respx.mock
def test_a_role_is_set_and_a_membership_removed_by_login(api: GithubkitApi) -> None:
    put = respx.put(f"{API}/orgs/acme/memberships/alice").mock(
        return_value=httpx.Response(200, json={})
    )
    deleted = respx.delete(f"{API}/orgs/acme/memberships/bob").mock(
        return_value=httpx.Response(204)
    )
    api.set_membership("acme", "alice", role="admin")
    api.remove_membership("acme", "bob")
    assert json.loads(put.calls.last.request.content) == {"role": "admin"}
    assert deleted.called


@respx.mock
def test_a_membership_state_is_read_and_none_where_github_has_no_membership(
    api: GithubkitApi,
) -> None:
    respx.get(f"{API}/orgs/acme/memberships/alice").mock(
        return_value=httpx.Response(200, json={"state": "pending", "role": "member"})
    )
    respx.get(f"{API}/orgs/acme/memberships/bob").mock(
        return_value=httpx.Response(404, json={"message": "Not Found"})
    )
    assert (api.membership_state("acme", "alice"), api.membership_state("acme", "bob")) == (
        "pending",
        None,
    )


@respx.mock
def test_a_teams_members_are_read_with_their_role_and_whether_inherited_where_github_says(
    api: GithubkitApi,
) -> None:
    said = user(2, "alice") | {"role": "maintainer", "inherited": False}
    respx.get(f"{API}/orgs/acme/teams/devs/members", params={"per_page": "100"}).mock(
        return_value=httpx.Response(200, json=[said, user(3, "bob")])
    )
    assert api.team_members("acme", "devs") == [
        TeamMemberData(2, "maintainer", False),
        TeamMemberData(3, None, None),
    ]


@respx.mock
def test_a_teams_invitations_are_read_with_each_invitees_login(api: GithubkitApi) -> None:
    respx.get(f"{API}/orgs/acme/teams/devs/invitations", params={"per_page": "100"}).mock(
        return_value=httpx.Response(200, json=[invitation(60, "bob", "direct_member")])
    )
    assert api.team_invitations("acme", "devs") == [InvitationData("bob", "direct_member")]


@respx.mock
def test_a_team_membership_is_set_plain_and_removed_by_login(api: GithubkitApi) -> None:
    put = respx.put(f"{API}/orgs/acme/teams/devs/memberships/alice").mock(
        return_value=httpx.Response(200, json={})
    )
    deleted = respx.delete(f"{API}/orgs/acme/teams/devs/memberships/bob").mock(
        return_value=httpx.Response(204)
    )
    api.set_team_membership("acme", "devs", "alice")
    api.remove_team_membership("acme", "devs", "bob")
    assert json.loads(put.calls.last.request.content) == {"role": "member"}
    assert deleted.called


@respx.mock
def test_a_team_membership_state_is_read_and_none_where_github_has_none(api: GithubkitApi) -> None:
    respx.get(f"{API}/orgs/acme/teams/devs/memberships/alice").mock(
        return_value=httpx.Response(200, json={"state": "active", "role": "member"})
    )
    respx.get(f"{API}/orgs/acme/teams/devs/memberships/bob").mock(
        return_value=httpx.Response(404, json={"message": "Not Found"})
    )
    states = [api.team_membership_state("acme", "devs", who) for who in ("alice", "bob")]
    assert states == ["active", None]


@respx.mock
def test_the_apps_installation_on_an_org_is_read_by_id(api: GithubkitApi) -> None:
    respx.get(f"{API}/orgs/acme/installation").mock(
        return_value=httpx.Response(200, json={"id": 456})
    )
    assert api.org_installation("acme") == 456


def test_only_an_unencrypted_pem_rsa_private_key_signs_as_an_apps_does() -> None:
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    pem = key.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.TraditionalOpenSSL,
        serialization.NoEncryption(),
    ).decode()
    locked = key.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.BestAvailableEncryption(b"pass"),
    ).decode()
    curve = (
        ec.generate_private_key(ec.SECP256R1())
        .private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.PKCS8,
            serialization.NoEncryption(),
        )
        .decode()
    )
    assert [signs(each) for each in (pem, locked, curve, "ghp_token", "")] == [
        True,
        False,
        False,
        False,
        False,
    ]


@respx.mock
def test_an_orgs_repos_are_read_with_their_settings_and_property_values(api: GithubkitApi) -> None:
    respx.get(f"{API}/orgs/acme/repos").mock(
        return_value=httpx.Response(
            200,
            json=[
                repository(9, "api", visibility="public", topics=["config"], has_wiki=False),
                repository(10, "web", topics=[]),
            ],
        )
    )
    values = [
        {
            "repository_id": 9,
            "repository_name": "api",
            "repository_full_name": "acme/api",
            "properties": [
                {"property_name": "treepos_handle", "value": "api"},
                {"property_name": "unset", "value": None},
                {"property_name": "areas", "value": ["web", "api"]},
            ],
        }
    ]
    respx.get(f"{API}/orgs/acme/properties/values").mock(
        return_value=httpx.Response(200, json=values)
    )
    assert api.repos("acme") == [
        RepoData(9, "api", "public", ("config",), False, {"description": None, "has_wiki": False}),
        RepoData(10, "web", "private", (), False, {"description": None}),
    ]
    assert api.property_values("acme") == {9: {"treepos_handle": "api", "areas": ("web", "api")}}


@respx.mock
def test_a_repo_is_made_with_its_custom_properties_and_changed_by_name(api: GithubkitApi) -> None:
    made = respx.post(f"{API}/orgs/acme/repos").mock(return_value=httpx.Response(201, json={}))
    changed = respx.patch(f"{API}/repos/acme/api").mock(return_value=httpx.Response(200, json={}))
    topics = respx.put(f"{API}/repos/acme/api/topics").mock(
        return_value=httpx.Response(200, json={"names": ["a"]})
    )
    marked = respx.patch(f"{API}/repos/acme/api/properties/values").mock(
        return_value=httpx.Response(204)
    )
    api.create_repo("acme", name="api", visibility="private", properties={"treepos_handle": "api"})
    api.update_repo("acme", "api", {"archived": True})
    api.set_topics("acme", "api", ("a",))
    api.set_properties("acme", "api", {"treepos_handle": "api"})
    assert json.loads(made.calls.last.request.content) == {
        "name": "api",
        "visibility": "private",
        "custom_properties": {"treepos_handle": "api"},
    }
    assert json.loads(changed.calls.last.request.content) == {"archived": True}
    assert json.loads(topics.calls.last.request.content) == {"names": ["a"]}
    assert json.loads(marked.calls.last.request.content) == {
        "properties": [{"property_name": "treepos_handle", "value": "api"}]
    }


@respx.mock
def test_property_definitions_are_read_and_defined(api: GithubkitApi) -> None:
    listed = [
        {
            "property_name": "treepos_status",
            "value_type": "single_select",
            "required": False,
            "allowed_values": ["managed", "removed"],
            "values_editable_by": "org_actors",
        },
        {"property_name": "team", "value_type": "string"},
    ]
    respx.get(f"{API}/orgs/acme/properties/schema").mock(
        return_value=httpx.Response(200, json=listed)
    )
    defined = respx.patch(f"{API}/orgs/acme/properties/schema").mock(
        return_value=httpx.Response(200, json=[])
    )
    assert api.property_definitions("acme") == [
        Definition("treepos_status", "single_select", ("managed", "removed")),
        Definition("team", "string", values_editable_by=None, required=None),  # GitHub didn't say
    ]
    api.define_properties("acme", (Definition("treepos_marks", "single_select", ("1",)),))
    assert json.loads(defined.calls.last.request.content) == {
        "properties": [
            {
                "property_name": "treepos_marks",
                "value_type": "single_select",
                "required": False,
                "values_editable_by": "org_actors",
                "allowed_values": ["1"],
            }
        ]
    }


def contents(path: str, **fields: Any) -> dict[str, Any]:
    """An entry as the contents endpoint gives it: the fields GitHub sends beside `fields`."""
    url = f"{API}/repos/acme/org-tree/contents/{path}"
    return {
        "name": path.rsplit("/", 1)[-1],
        "path": path,
        "sha": "a" * 40,
        "size": 9,
        "url": url,
        "git_url": None,
        "html_url": None,
        "download_url": None,
        "_links": {"self": url, "git": None, "html": None},
    } | fields


@respx.mock
def test_a_file_is_read_at_its_ref_and_decoded(api: GithubkitApi) -> None:
    text = base64.b64encode(b"kind: team\n").decode()
    route = respx.get(f"{API}/repos/acme/org-tree/contents/teams/devs.yaml").mock(
        return_value=httpx.Response(
            200, json=contents("teams/devs.yaml", type="file", encoding="base64", content=text)
        )
    )
    assert api.file("acme", "org-tree", "teams/devs.yaml", ref="main") == FileData(
        "file", b"kind: team\n"
    )
    assert route.calls.last.request.url.params["ref"] == "main"


@respx.mock
def test_a_file_too_big_for_the_contents_api_comes_with_no_content(api: GithubkitApi) -> None:
    big = contents("big.yaml", type="file", encoding="none", content="")
    respx.get(f"{API}/repos/acme/org-tree/contents/big.yaml").mock(
        return_value=httpx.Response(200, json=big)
    )
    assert api.file("acme", "org-tree", "big.yaml", ref="main") == FileData("file", None)


@respx.mock
def test_a_folder_or_a_link_is_said_to_be_one_with_no_content(api: GithubkitApi) -> None:
    respx.get(f"{API}/repos/acme/org-tree/contents/teams").mock(
        return_value=httpx.Response(200, json=[contents("teams/devs.yaml", type="file")])
    )
    respx.get(f"{API}/repos/acme/org-tree/contents/link.yaml").mock(
        return_value=httpx.Response(200, json=contents("link.yaml", type="symlink", target="x"))
    )
    assert api.file("acme", "org-tree", "teams", ref="main") == FileData("dir", None)
    assert api.file("acme", "org-tree", "link.yaml", ref="main") == FileData("symlink", None)


@respx.mock
def test_a_file_that_isnt_there_is_an_api_error_with_githubs_404(api: GithubkitApi) -> None:
    respx.get(f"{API}/repos/acme/org-tree/contents/gone.yaml").mock(
        return_value=httpx.Response(404, json={"message": "Not Found"})
    )
    with pytest.raises(ApiError) as raised:
        api.file("acme", "org-tree", "gone.yaml", ref="main")
    assert raised.value.status == 404


def branch(name: str) -> dict[str, Any]:
    """A branch as the list endpoint gives it, with every field its schema requires."""
    return {"name": name, "commit": {"sha": "a" * 40, "url": f"{API}/commits"}, "protected": False}


@respx.mock
def test_every_page_of_a_repos_branches_is_read_by_name(api: GithubkitApi) -> None:
    second = f"{API}/repositories/2/branches?per_page=100&page=2"
    respx.get(f"{API}/repos/acme/org-tree/branches", params={"page": "2"}).mock(
        return_value=httpx.Response(200, json=[branch("main")])
    )
    respx.get(f"{API}/repos/acme/org-tree/branches").mock(
        return_value=httpx.Response(
            200, json=[branch("dev")], headers={"link": f'<{second}>; rel="next"'}
        )
    )
    respx.get(second).mock(return_value=httpx.Response(200, json=[branch("main")]))
    assert api.branches("acme", "org-tree") == ["dev", "main"]


@respx.mock
def test_a_comparison_is_read_for_its_status(api: GithubkitApi) -> None:
    sha = "3f9c2e1a4b5c6d7e8f9a0b1c2d3e4f5a6b7c8d9e"
    route = respx.get(f"{API}/repos/acme/org-tree/compare/main...{sha}").mock(
        return_value=httpx.Response(200, json={"status": "behind", "ahead_by": 0, "behind_by": 3})
    )
    assert api.compare("acme", "org-tree", "main", sha) == "behind"
    assert route.called


@respx.mock
@pytest.mark.parametrize(
    ("name", "sent"), [("feat/x", "feat/x"), ("a#b", "a%23b"), ("c?d", "c%3Fd"), ("e%f", "e%25f")]
)
def test_a_branch_is_compared_by_its_name_escaped_but_for_its_slashes(
    api: GithubkitApi, name: str, sent: str
) -> None:
    route = respx.get(url__regex=r".*/compare/.*").mock(
        return_value=httpx.Response(200, json={"status": "behind"})
    )
    api.compare("acme", "org-tree", name, "abc")
    path = route.calls.last.request.url.raw_path.decode()
    assert path == f"/repos/acme/org-tree/compare/{sent}...abc?per_page=1"


@respx.mock
def test_a_repos_settings_only_it_holds_are_read_from_the_repo_alone(api: GithubkitApi) -> None:
    answer = {
        "id": 9,
        "has_wiki": True,
        "allow_squash_merge": False,
        "merge_commit_title": "PR_TITLE",
    }
    respx.get(f"{API}/repos/acme/api").mock(return_value=httpx.Response(200, json=answer))
    assert api.repo_settings("acme", "api") == {
        "allow_squash_merge": False,
        "merge_commit_title": "PR_TITLE",
    }


@respx.mock
def test_a_repos_default_branch_is_read_from_the_repo(api: GithubkitApi) -> None:
    respx.get(f"{API}/repos/acme/org-tree").mock(
        return_value=httpx.Response(200, json={"id": 2, "default_branch": "trunk"})
    )
    assert api.default_branch("acme", "org-tree") == "trunk"


@respx.mock
def test_an_org_is_read_with_its_plan_by_name_and_its_settings_but_nothing_else(
    api: GithubkitApi,
) -> None:
    answer = {
        "login": "acme",
        "plan": {"name": "free"},
        "blog": None,
        "web_commit_signoff_required": True,
    }
    route = respx.get(f"{API}/orgs/acme")
    route.mock(return_value=httpx.Response(200, json=answer))
    settings: dict[str, object] = {"blog": None, "web_commit_signoff_required": True}
    assert api.org("acme") == OrgData("free", settings)
    route.mock(return_value=httpx.Response(200, json={"login": "acme"}))
    assert api.org("acme") == OrgData(None, {})  # GitHub shows the plan only to some


@respx.mock
def test_a_plan_without_its_name_is_an_api_error(api: GithubkitApi) -> None:
    respx.get(f"{API}/orgs/acme").mock(
        return_value=httpx.Response(200, json={"login": "acme", "plan": {"seats": 0}})
    )
    with pytest.raises(ApiError, match="names a plan without its name"):
        api.org("acme")


@respx.mock
def test_an_org_update_sends_only_what_changes(api: GithubkitApi) -> None:
    route = respx.patch(f"{API}/orgs/acme").mock(
        return_value=httpx.Response(200, json={"login": "acme"})
    )
    api.update_org("acme", {"default_repository_permission": "none", "blog": ""})
    body = json.loads(route.calls.last.request.content)
    assert body == {"default_repository_permission": "none", "blog": ""}
