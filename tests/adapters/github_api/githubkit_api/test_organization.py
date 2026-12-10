"""The org's settings and plan, read and changed."""

import httpx
import pytest
import respx
from tests.support.github_answers import (
    API,
    org,
)
from tests.support.githubkit_client import quick_transport, sent

from treepos.adapters.github_api.api.errors import ApiError
from treepos.adapters.github_api.api.organization import OrgData
from treepos.adapters.github_api.githubkit_api.organization import OrgClient


@pytest.fixture
def api() -> OrgClient:
    return OrgClient(quick_transport())


@respx.mock
def test_an_org_is_read_with_its_plan_by_name_and_its_settings_but_nothing_else(
    api: OrgClient,
) -> None:
    answer = org(plan={"name": "free"}, blog=None, web_commit_signoff_required=True)
    respx.get(f"{API}/orgs/acme").mock(return_value=httpx.Response(200, json=answer))
    settings: dict[str, object] = {"blog": None, "web_commit_signoff_required": True}
    assert api.org("acme") == OrgData("free", settings)


@respx.mock
def test_an_org_whose_plan_github_doesnt_show_is_read_with_none(api: OrgClient) -> None:
    respx.get(f"{API}/orgs/acme").mock(return_value=httpx.Response(200, json=org()))
    assert api.org("acme").plan is None


@respx.mock
def test_a_plan_without_its_name_is_an_api_error(api: OrgClient) -> None:
    respx.get(f"{API}/orgs/acme").mock(
        return_value=httpx.Response(200, json=org(plan={"seats": 0}))
    )
    with pytest.raises(ApiError, match="names a plan without its name"):
        api.org("acme")


@respx.mock
def test_an_org_update_sends_only_what_changes(api: OrgClient) -> None:
    route = respx.patch(f"{API}/orgs/acme").mock(return_value=httpx.Response(200, json=org()))
    api.update_org("acme", {"default_repository_permission": "none", "blog": ""})
    assert sent(route) == {"default_repository_permission": "none", "blog": ""}
