"""An org's repos listed, read by name, made and changed, with their custom properties."""

from typing import Any

import httpx
import pytest
import respx
from tests.support.github_answers import (
    API,
    repository,
)
from tests.support.github_data import repo_data
from tests.support.githubkit_client import ORG_REPOS, quick_transport, sent

from treepos.adapters.github_api.api.errors import ApiError
from treepos.adapters.github_api.githubkit_api.repos import ReposClient
from treepos.github.repository.provider import PROVIDER


@pytest.fixture
def api() -> ReposClient:
    return ReposClient(quick_transport())


@respx.mock
def test_an_orgs_repos_are_read_with_their_settings(api: ReposClient) -> None:
    respx.get(ORG_REPOS).mock(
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
    api: ReposClient,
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
    api: ReposClient,
) -> None:
    made = respx.post(ORG_REPOS).mock(return_value=httpx.Response(201, json={"id": 9}))
    properties = {"treepos_handle": "api"}
    assert api.create_repo("acme", name="api", visibility="private", properties=properties) == 9
    assert sent(made) == {
        "name": "api",
        "visibility": "private",
        "custom_properties": {"treepos_handle": "api"},
    }


@respx.mock
def test_a_repo_made_with_an_answer_that_lacks_its_id_is_an_error(api: ReposClient) -> None:
    respx.post(ORG_REPOS).mock(return_value=httpx.Response(201, json={}))
    with pytest.raises(ApiError, match="lacks its ID"):
        api.create_repo("acme", name="api", visibility="private", properties={})


@respx.mock
def test_a_repo_is_changed_by_name(api: ReposClient) -> None:
    changed = respx.patch(f"{API}/repos/acme/api").mock(return_value=httpx.Response(200, json={}))
    api.update_repo("acme", "api", {"archived": True})
    assert sent(changed) == {"archived": True}


@respx.mock
def test_a_repos_topics_are_set(api: ReposClient) -> None:
    topics = respx.put(f"{API}/repos/acme/api/topics").mock(
        return_value=httpx.Response(200, json={"names": ["a"]})
    )
    api.set_topics("acme", "api", ("a",))
    assert sent(topics) == {"names": ["a"]}


@respx.mock
def test_a_repos_custom_property_values_are_set(api: ReposClient) -> None:
    marked = respx.patch(f"{API}/repos/acme/api/properties/values").mock(
        return_value=httpx.Response(204)
    )
    api.set_properties("acme", "api", {"treepos_handle": "api"})
    assert sent(marked) == {"properties": [{"property_name": "treepos_handle", "value": "api"}]}


def alone(**fields: Any) -> dict[str, Any]:
    """Repo api as GitHub gives it read by its name, with no topics or custom properties unless
    `fields` say."""
    return repository(9, "api", topics=[], custom_properties={}) | fields


@respx.mock
def test_a_repo_read_by_its_name_holds_every_setting_and_its_custom_properties(
    api: ReposClient,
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
def test_a_repo_read_by_its_name_whose_answer_isnt_an_object_is_an_error(api: ReposClient) -> None:
    respx.get(f"{API}/repos/acme/api").mock(return_value=httpx.Response(200, json=["api"]))
    with pytest.raises(ApiError, match="acme/api isn't an object"):
        api.repo("acme", "api")


@respx.mock
def test_a_repo_read_by_its_name_without_custom_properties_holds_none(api: ReposClient) -> None:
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
    api: ReposClient, answer: dict[str, Any]
) -> None:
    respx.get(f"{API}/repos/acme/api").mock(return_value=httpx.Response(200, json=answer))
    with pytest.raises(ApiError, match="repo api in acme"):
        api.repo("acme", "api")
