"""Signing in: the signed-in account, and an App's installation on an org."""

import httpx
import pytest
import respx
from tests.support.github_answers import (
    API,
    installation,
    user,
)
from tests.support.githubkit_client import quick_transport

from treepos.adapters.github_api.api.account import Account
from treepos.adapters.github_api.api.errors import ApiError
from treepos.adapters.github_api.githubkit_api.session import SessionClient


@pytest.fixture
def api() -> SessionClient:
    return SessionClient(quick_transport())


@respx.mock
def test_the_signed_in_account_is_read_by_its_id_and_login(api: SessionClient) -> None:
    respx.get(f"{API}/user").mock(return_value=httpx.Response(200, json=user(7, "bot")))
    assert api.identity() == Account(7, "bot")


@respx.mock
def test_an_answer_naming_no_account_id_is_an_api_error(api: SessionClient) -> None:
    respx.get(f"{API}/user").mock(
        return_value=httpx.Response(
            200, json={k: v for k, v in user(7, "bot").items() if k != "id"}
        )
    )
    with pytest.raises(ApiError, match="names no ID and login"):
        api.identity()


@respx.mock
def test_the_apps_installation_on_an_org_is_read_by_id(api: SessionClient) -> None:
    respx.get(f"{API}/orgs/acme/installation").mock(
        return_value=httpx.Response(200, json=installation(456))
    )
    assert api.org_installation("acme") == 456
