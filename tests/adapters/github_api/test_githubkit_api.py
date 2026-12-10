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
from tests.support.github_answers import (
    API,
    branch,
    comparison,
    contents,
    installation,
    invitation,
    membership,
    org,
    repository,
    team,
    user,
)
from tests.support.github_data import SHA, repo_data, team_data
from tests.support.private_key import private_key
from tests.support.retrying import quick

from treepos.adapters.github_api.api.account import Account
from treepos.adapters.github_api.api.errors import ApiError
from treepos.adapters.github_api.api.organization import OrgData
from treepos.adapters.github_api.api.people import InvitationData
from treepos.adapters.github_api.api.source import FileData
from treepos.adapters.github_api.api.team_members import TeamMemberData
from treepos.adapters.github_api.githubkit_api import (
    TIMEOUT,
    GithubkitApi,
    app_client,
    client,
    signs,
)
from treepos.adapters.github_api.retrying import Retrying
from treepos.github.mark_properties.definitions import Definition
from treepos.github.repository.provider import PROVIDER


def sent(route: respx.Route) -> Any:
    """What the adapter sent the route, as the JSON it parses to."""
    return json.loads(route.calls.last.request.content)


@pytest.fixture
def api() -> GithubkitApi:
    return GithubkitApi(client("token", retrying=quick()))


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
        team_data("eng", name="Eng"),
        team_data("devs", id=2, name="Devs", parent="Eng"),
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
    said = str(raised.value)
    assert said.startswith("GitHub answered 422: Validation Failed")
    for reason in ("a nested team can't be secret", "name already_exists", "something else"):
        assert reason in said


@respx.mock
def test_a_call_that_never_got_an_answer_is_an_api_error_with_no_status(api: GithubkitApi) -> None:
    respx.get(f"{API}/orgs/acme/teams").mock(side_effect=httpx.ConnectError("refused"))
    with pytest.raises(ApiError, match="answer never came") as raised:
        api.teams("acme")
    assert (raised.value.status, raised.value.retried) == (None, True)


@respx.mock
def test_a_team_is_created_with_its_name_privacy_and_parents_id(api: GithubkitApi) -> None:
    created = respx.post(f"{API}/orgs/acme/teams").mock(return_value=httpx.Response(201, json={}))
    api.create_team("acme", name="devs", privacy="closed", parent_id=1)
    assert sent(created) == {"name": "devs", "privacy": "closed", "parent_team_id": 1}


@respx.mock
def test_a_team_with_no_parent_is_created_without_one(api: GithubkitApi) -> None:
    created = respx.post(f"{API}/orgs/acme/teams").mock(return_value=httpx.Response(201, json={}))
    api.create_team("acme", name="eng", privacy="secret", parent_id=None)
    assert sent(created) == {"name": "eng", "privacy": "secret"}


@respx.mock
def test_an_update_sends_only_what_changes_and_clears_a_parent_with_null(api: GithubkitApi) -> None:
    updated = respx.patch(f"{API}/orgs/acme/teams/devs").mock(
        return_value=httpx.Response(200, json={})
    )
    api.update_team("acme", "devs", {"name": "Developers", "parent_team_id": None})
    assert sent(updated) == {"name": "Developers", "parent_team_id": None}


@respx.mock
def test_a_team_is_deleted_by_slug(api: GithubkitApi) -> None:
    deleted = respx.delete(f"{API}/orgs/acme/teams/devs").mock(return_value=httpx.Response(204))
    api.delete_team("acme", "devs")
    assert deleted.called


def test_the_client_keeps_no_http_cache_so_each_read_asks_github_afresh() -> None:
    # GitHub marks some answers cacheable for a minute; apply's re-read must never get one.
    assert client("token").config.http_cache is False


def test_the_client_retries_as_the_runs_policy_says_and_times_out() -> None:
    policy = Retrying()
    config = client("token", retrying=policy).config
    settings: Any = config  # githubkit's settings, its timeout untyped
    timeout: object = settings.timeout
    assert (config.auto_retry, timeout) == (policy, TIMEOUT)


@respx.mock
def test_a_read_github_answers_5xx_is_tried_again_until_it_answers(api: GithubkitApi) -> None:
    route = respx.get(f"{API}/orgs/acme/teams").mock(
        side_effect=[httpx.Response(503), httpx.Response(200, json=[])]
    )
    assert api.teams("acme") == []
    assert route.call_count == 2


@respx.mock
def test_a_create_github_answers_5xx_is_tried_again_until_it_answers(api: GithubkitApi) -> None:
    route = respx.post(f"{API}/orgs/acme/teams").mock(
        side_effect=[httpx.Response(503), httpx.Response(201, json={})]
    )
    api.create_team("acme", name="devs", privacy="closed", parent_id=None)
    assert route.call_count == 2


@respx.mock
def test_a_create_whose_answer_was_lost_then_refused_says_it_may_have_been_made(
    api: GithubkitApi,
) -> None:
    taken = httpx.Response(422, json={"message": "Validation Failed"})
    route = respx.post(API_ORG_REPOS).mock(
        side_effect=[httpx.RemoteProtocolError("peer closed connection"), taken]
    )
    with pytest.raises(ApiError, match="422") as raised:
        api.create_repo("acme", name="api", visibility="private", properties={})
    assert (route.call_count, raised.value.retried) == (2, True)


@respx.mock
def test_a_write_github_says_is_still_changing_is_tried_again_until_it_takes(
    api: GithubkitApi,
) -> None:
    route = respx.patch(f"{API}/orgs/acme/teams/devs").mock(
        side_effect=[httpx.Response(409), httpx.Response(200, json={})]
    )
    api.update_team("acme", "devs", {"name": "Developers"})
    assert route.call_count == 2


@respx.mock
def test_a_rate_limit_too_long_to_wait_out_says_when_it_resets(api: GithubkitApi) -> None:
    limited = httpx.Response(403, headers={"retry-after": "3600"}, json={"message": "slow down"})
    route = respx.get(f"{API}/orgs/acme/teams").mock(return_value=limited)
    with pytest.raises(ApiError, match=r"rate limited it until \d\d:\d\d:\d\d UTC: slow down"):
        api.teams("acme")
    assert route.call_count == 1


def as_installation(installation: int) -> GithubkitApi:
    """An installation's client; each test's an installation of its own, since githubkit caches
    an installation's token across clients."""
    return GithubkitApi(app_client(123, private_key(), installation, retrying=quick()))


def token(installation: int) -> str:
    return f"{API}/app/installations/{installation}/access_tokens"


MINTED = httpx.Response(201, json={"token": "t", "expires_at": "2099-01-01T00:00:00Z"})


@respx.mock
def test_a_refusal_of_an_installation_token_is_github_s_answer_to_it() -> None:
    refused = httpx.Response(403, json={"message": "the App is suspended"})
    respx.post(token(901)).mock(return_value=refused)
    with pytest.raises(ApiError, match="GitHub answered 403: the App is suspended") as raised:
        as_installation(901).installation_reads()
    assert raised.value.status == 403


@respx.mock
def test_a_delete_tried_again_only_for_its_token_isnt_one_github_may_have_carried_out() -> None:
    respx.post(token(902)).mock(side_effect=[httpx.Response(502), MINTED])
    respx.delete(f"{API}/orgs/acme/teams/devs").mock(return_value=httpx.Response(404))
    with pytest.raises(ApiError, match="404") as raised:
        as_installation(902).delete_team("acme", "devs")
    assert raised.value.retried is False


@respx.mock
def test_the_signed_in_account_is_read_by_its_id_and_login(api: GithubkitApi) -> None:
    respx.get(f"{API}/user").mock(return_value=httpx.Response(200, json=user(7, "bot")))
    assert api.identity() == Account(7, "bot")


@respx.mock
def test_an_answer_naming_no_account_id_is_an_api_error(api: GithubkitApi) -> None:
    respx.get(f"{API}/user").mock(
        return_value=httpx.Response(
            200, json={k: v for k, v in user(7, "bot").items() if k != "id"}
        )
    )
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
    invited = respx.post(f"{API}/orgs/acme/invitations").mock(
        return_value=httpx.Response(201, json=invitation(52, "alice", "direct_member"))
    )
    api.invite("acme", 2, role="direct_member")
    assert sent(invited) == {"invitee_id": 2, "role": "direct_member"}


@respx.mock
def test_a_role_is_set_by_login(api: GithubkitApi) -> None:
    put = respx.put(f"{API}/orgs/acme/memberships/alice").mock(
        return_value=httpx.Response(200, json=membership("active", "admin"))
    )
    api.set_membership("acme", "alice", role="admin")
    assert sent(put) == {"role": "admin"}


@respx.mock
def test_a_membership_is_removed_by_login(api: GithubkitApi) -> None:
    deleted = respx.delete(f"{API}/orgs/acme/memberships/bob").mock(
        return_value=httpx.Response(204)
    )
    api.remove_membership("acme", "bob")
    assert deleted.called


@respx.mock
def test_a_membership_state_is_read(api: GithubkitApi) -> None:
    respx.get(f"{API}/orgs/acme/memberships/alice").mock(
        return_value=httpx.Response(200, json=membership("pending"))
    )
    assert api.membership_state("acme", "alice") == "pending"


@respx.mock
def test_no_membership_state_is_read_where_github_has_no_membership(api: GithubkitApi) -> None:
    respx.get(f"{API}/orgs/acme/memberships/bob").mock(
        return_value=httpx.Response(404, json={"message": "Not Found"})
    )
    assert api.membership_state("acme", "bob") is None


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
def test_a_team_membership_is_set_plain_by_login(api: GithubkitApi) -> None:
    put = respx.put(f"{API}/orgs/acme/teams/devs/memberships/alice").mock(
        return_value=httpx.Response(200, json=membership("active"))
    )
    api.set_team_membership("acme", "devs", "alice")
    assert sent(put) == {"role": "member"}


@respx.mock
def test_a_team_membership_is_removed_by_login(api: GithubkitApi) -> None:
    deleted = respx.delete(f"{API}/orgs/acme/teams/devs/memberships/bob").mock(
        return_value=httpx.Response(204)
    )
    api.remove_team_membership("acme", "devs", "bob")
    assert deleted.called


@respx.mock
def test_a_team_membership_state_is_read(api: GithubkitApi) -> None:
    respx.get(f"{API}/orgs/acme/teams/devs/memberships/alice").mock(
        return_value=httpx.Response(200, json=membership("active"))
    )
    assert api.team_membership_state("acme", "devs", "alice") == "active"


@respx.mock
def test_no_team_membership_state_is_read_where_github_has_none(api: GithubkitApi) -> None:
    respx.get(f"{API}/orgs/acme/teams/devs/memberships/bob").mock(
        return_value=httpx.Response(404, json={"message": "Not Found"})
    )
    assert api.team_membership_state("acme", "devs", "bob") is None


@respx.mock
def test_the_apps_installation_on_an_org_is_read_by_id(api: GithubkitApi) -> None:
    respx.get(f"{API}/orgs/acme/installation").mock(
        return_value=httpx.Response(200, json=installation(456))
    )
    assert api.org_installation("acme") == 456


def pem(
    key: Any, form: serialization.PrivateFormat, how: serialization.KeySerializationEncryption
) -> str:
    return key.private_bytes(serialization.Encoding.PEM, form, how).decode()


RSA = rsa.generate_private_key(public_exponent=65537, key_size=2048)
PRIVATE_KEYS = {
    "an unencrypted RSA key": (
        pem(RSA, serialization.PrivateFormat.TraditionalOpenSSL, serialization.NoEncryption()),
        True,
    ),
    "an encrypted RSA key": (
        pem(
            RSA,
            serialization.PrivateFormat.PKCS8,
            serialization.BestAvailableEncryption(b"pass"),
        ),
        False,
    ),
    "an elliptic-curve key": (
        pem(
            ec.generate_private_key(ec.SECP256R1()),
            serialization.PrivateFormat.PKCS8,
            serialization.NoEncryption(),
        ),
        False,
    ),
    "a token": ("ghp_token", False),
    "nothing": ("", False),
}


@pytest.mark.parametrize(
    ("credential", "signs_as_an_app"), PRIVATE_KEYS.values(), ids=PRIVATE_KEYS.keys()
)
def test_only_an_unencrypted_pem_rsa_private_key_signs_as_an_apps_does(
    credential: str, signs_as_an_app: bool
) -> None:
    assert signs(credential) is signs_as_an_app


API_ORG_REPOS = f"{API}/orgs/acme/repos"


@respx.mock
def test_an_orgs_repos_are_read_with_their_settings(api: GithubkitApi) -> None:
    respx.get(API_ORG_REPOS).mock(
        return_value=httpx.Response(
            200,
            json=[
                repository(9, "api", visibility="public", topics=["config"], has_wiki=False),
                repository(10, "web", topics=[]),
            ],
        )
    )
    assert api.repos("acme") == [
        repo_data(
            "api",
            id=9,
            visibility="public",
            topics=("config",),
            settings={"description": None, "has_wiki": False},
        ),
        repo_data("web", id=10, settings={"description": None}),
    ]


@respx.mock
def test_each_repos_custom_property_values_are_read_by_its_id_leaving_out_the_unset(
    api: GithubkitApi,
) -> None:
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
    assert api.property_values("acme") == {9: {"treepos_handle": "api", "areas": ("web", "api")}}


@respx.mock
def test_a_repo_is_made_with_its_custom_properties_and_its_id_is_the_answers(
    api: GithubkitApi,
) -> None:
    made = respx.post(API_ORG_REPOS).mock(return_value=httpx.Response(201, json={"id": 9}))
    properties = {"treepos_handle": "api"}
    assert api.create_repo("acme", name="api", visibility="private", properties=properties) == 9
    assert sent(made) == {
        "name": "api",
        "visibility": "private",
        "custom_properties": {"treepos_handle": "api"},
    }


@respx.mock
def test_a_repo_made_with_an_answer_that_lacks_its_id_is_an_error(api: GithubkitApi) -> None:
    respx.post(API_ORG_REPOS).mock(return_value=httpx.Response(201, json={}))
    with pytest.raises(ApiError, match="lacks its ID"):
        api.create_repo("acme", name="api", visibility="private", properties={})


@respx.mock
def test_a_repo_is_changed_by_name(api: GithubkitApi) -> None:
    changed = respx.patch(f"{API}/repos/acme/api").mock(return_value=httpx.Response(200, json={}))
    api.update_repo("acme", "api", {"archived": True})
    assert sent(changed) == {"archived": True}


@respx.mock
def test_a_repos_topics_are_set(api: GithubkitApi) -> None:
    topics = respx.put(f"{API}/repos/acme/api/topics").mock(
        return_value=httpx.Response(200, json={"names": ["a"]})
    )
    api.set_topics("acme", "api", ("a",))
    assert sent(topics) == {"names": ["a"]}


@respx.mock
def test_a_repos_custom_property_values_are_set(api: GithubkitApi) -> None:
    marked = respx.patch(f"{API}/repos/acme/api/properties/values").mock(
        return_value=httpx.Response(204)
    )
    api.set_properties("acme", "api", {"treepos_handle": "api"})
    assert sent(marked) == {"properties": [{"property_name": "treepos_handle", "value": "api"}]}


@respx.mock
def test_property_definitions_are_read_leaving_unsaid_fields_none(api: GithubkitApi) -> None:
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
    assert api.property_definitions("acme") == [
        Definition("treepos_status", "single_select", ("managed", "removed")),
        Definition("team", "string", values_editable_by=None, required=None),  # GitHub didn't say
    ]


@respx.mock
def test_property_definitions_are_defined_as_their_definitions_say(api: GithubkitApi) -> None:
    defined = respx.patch(f"{API}/orgs/acme/properties/schema").mock(
        return_value=httpx.Response(200, json=[])
    )
    api.define_properties("acme", (Definition("treepos_marks", "single_select", ("1",)),))
    assert sent(defined) == {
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
def test_a_folder_is_said_to_be_one_with_no_content(api: GithubkitApi) -> None:
    respx.get(f"{API}/repos/acme/org-tree/contents/teams").mock(
        return_value=httpx.Response(200, json=[contents("teams/devs.yaml", type="file")])
    )
    assert api.file("acme", "org-tree", "teams", ref="main") == FileData("dir", None)


@respx.mock
def test_a_link_is_said_to_be_one_with_no_content(api: GithubkitApi) -> None:
    respx.get(f"{API}/repos/acme/org-tree/contents/link.yaml").mock(
        return_value=httpx.Response(200, json=contents("link.yaml", type="symlink", target="x"))
    )
    assert api.file("acme", "org-tree", "link.yaml", ref="main") == FileData("symlink", None)


@respx.mock
def test_a_file_that_isnt_there_is_an_api_error_with_githubs_404(api: GithubkitApi) -> None:
    respx.get(f"{API}/repos/acme/org-tree/contents/gone.yaml").mock(
        return_value=httpx.Response(404, json={"message": "Not Found"})
    )
    with pytest.raises(ApiError) as raised:
        api.file("acme", "org-tree", "gone.yaml", ref="main")
    assert raised.value.status == 404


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
    route = respx.get(f"{API}/repos/acme/org-tree/compare/main...{SHA}").mock(
        return_value=httpx.Response(200, json=comparison("behind"))
    )
    assert api.compare("acme", "org-tree", "main", SHA) == "behind"
    assert route.called


@respx.mock
@pytest.mark.parametrize(
    ("name", "escaped"),
    [("feat/x", "feat/x"), ("a#b", "a%23b"), ("c?d", "c%3Fd"), ("e%f", "e%25f")],
)
def test_a_branch_is_compared_by_its_name_escaped_but_for_its_slashes(
    api: GithubkitApi, name: str, escaped: str
) -> None:
    route = respx.get(url__regex=r".*/compare/.*").mock(
        return_value=httpx.Response(200, json=comparison("behind"))
    )
    api.compare("acme", "org-tree", name, "abc")
    path = route.calls.last.request.url.raw_path.decode().split("?")[0]
    assert path == f"/repos/acme/org-tree/compare/{escaped}...abc"


def alone(**fields: Any) -> dict[str, Any]:
    """Repo api as GitHub gives it read by its name, with no topics or custom properties unless
    `fields` say."""
    return repository(9, "api", topics=[], custom_properties={}) | fields


@respx.mock
def test_a_repo_read_by_its_name_holds_every_setting_and_its_custom_properties(
    api: GithubkitApi,
) -> None:
    properties = {"treepos_handle": "api", "teams": ["a", "b"], "cost_centre": None}
    answer = alone(
        topics=["config"],
        has_wiki=True,
        allow_squash_merge=False,
        merge_commit_title="PR_TITLE",
        custom_properties=properties,
    )
    respx.get(f"{API}/repos/acme/api").mock(return_value=httpx.Response(200, json=answer))
    read = api.repo("acme", "api")
    assert (read.id, read.name, read.visibility, read.topics, read.archived) == (
        9,
        "api",
        "private",
        ("config",),
        False,
    )
    assert {
        k: read.settings[k] for k in ("has_wiki", "allow_squash_merge", "merge_commit_title")
    } == {
        "has_wiki": True,
        "allow_squash_merge": False,
        "merge_commit_title": "PR_TITLE",
    }
    assert read.properties == {"treepos_handle": "api", "teams": ("a", "b")}
    assert set(read.settings) <= set(PROVIDER)


@respx.mock
def test_a_repo_read_by_its_name_whose_answer_isnt_an_object_is_an_error(api: GithubkitApi) -> None:
    respx.get(f"{API}/repos/acme/api").mock(return_value=httpx.Response(200, json=["api"]))
    with pytest.raises(ApiError, match="acme/api isn't an object"):
        api.repo("acme", "api")


@respx.mock
def test_a_repo_read_by_its_name_without_custom_properties_holds_none(api: GithubkitApi) -> None:
    answer = repository(9, "api", topics=[])
    respx.get(f"{API}/repos/acme/api").mock(return_value=httpx.Response(200, json=answer))
    assert api.repo("acme", "api").properties is None


@pytest.mark.parametrize(
    "answer",
    [
        alone(custom_properties={"treepos_handle": 7}),
        alone(custom_properties={"teams": ["a", 7]}),
        repository(9, "api", custom_properties={}),
        alone(id=None),
        alone(archived=None),
    ],
    ids=["a value no string", "a value holding no string", "no topics", "no ID", "no archived"],
)
@respx.mock
def test_a_repo_read_by_its_name_that_cant_be_read_whole_is_an_error(
    api: GithubkitApi, answer: dict[str, Any]
) -> None:
    respx.get(f"{API}/repos/acme/api").mock(return_value=httpx.Response(200, json=answer))
    with pytest.raises(ApiError, match="repo api in acme"):
        api.repo("acme", "api")


@respx.mock
def test_a_repos_default_branch_is_read_from_the_repo(api: GithubkitApi) -> None:
    respx.get(f"{API}/repos/acme/org-tree").mock(
        return_value=httpx.Response(200, json=repository(2, "org-tree", default_branch="trunk"))
    )
    assert api.default_branch("acme", "org-tree") == "trunk"


@respx.mock
def test_an_org_is_read_with_its_plan_by_name_and_its_settings_but_nothing_else(
    api: GithubkitApi,
) -> None:
    answer = org(plan={"name": "free"}, blog=None, web_commit_signoff_required=True)
    respx.get(f"{API}/orgs/acme").mock(return_value=httpx.Response(200, json=answer))
    settings: dict[str, object] = {"blog": None, "web_commit_signoff_required": True}
    assert api.org("acme") == OrgData("free", settings)


@respx.mock
def test_an_org_whose_plan_github_doesnt_show_is_read_with_none(api: GithubkitApi) -> None:
    respx.get(f"{API}/orgs/acme").mock(return_value=httpx.Response(200, json=org()))
    assert api.org("acme").plan is None


@respx.mock
def test_a_plan_without_its_name_is_an_api_error(api: GithubkitApi) -> None:
    respx.get(f"{API}/orgs/acme").mock(
        return_value=httpx.Response(200, json=org(plan={"seats": 0}))
    )
    with pytest.raises(ApiError, match="names a plan without its name"):
        api.org("acme")


@respx.mock
def test_a_request_githubkit_refuses_before_sending_it_is_an_api_error(api: GithubkitApi) -> None:
    with pytest.raises(ApiError, match="takes no 'maintain' for default_repository_permission"):
        api.update_org("acme", {"default_repository_permission": "maintain"})


@respx.mock
def test_an_org_update_sends_only_what_changes(api: GithubkitApi) -> None:
    route = respx.patch(f"{API}/orgs/acme").mock(return_value=httpx.Response(200, json=org()))
    api.update_org("acme", {"default_repository_permission": "none", "blog": ""})
    assert sent(route) == {"default_repository_permission": "none", "blog": ""}
