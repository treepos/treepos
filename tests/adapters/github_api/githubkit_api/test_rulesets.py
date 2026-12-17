"""A repo's branch rulesets, listed, each read in full, and written, as GitHub's JSON has them."""

from typing import Any

import httpx
import pytest
import respx
from tests.support.github_answers import API
from tests.support.githubkit_client import quick_transport, sent

from treepos.adapters.github_api.api.errors import ApiError
from treepos.adapters.github_api.api.rulesets import RulesetData
from treepos.adapters.github_api.githubkit_api.rulesets import RulesetsClient
from treepos.core.json import JSON

RULESETS = f"{API}/repos/acme/api/rulesets"
ADMIN: JSON = {"actor_id": 1, "actor_type": "OrganizationAdmin", "bypass_mode": "always"}
DETAIL: dict[str, Any] = {
    "id": 7,
    "name": "treepos branch: main",
    "target": "branch",
    "enforcement": "active",
    "bypass_actors": [ADMIN],
    "conditions": {"ref_name": {"include": ["refs/heads/main"], "exclude": ["refs/heads/old"]}},
    "rules": [
        {"type": "deletion"},
        {"type": "pull_request", "parameters": {"required_approving_review_count": 1}},
    ],
}

BODY: dict[str, Any] = {
    "name": "treepos branch: main",
    "target": "branch",
    "enforcement": "active",
    "bypass_actors": [ADMIN],
    "conditions": {"ref_name": {"include": ["refs/heads/main"], "exclude": []}},
    "rules": [{"type": "deletion"}],
}


@pytest.fixture
def api() -> RulesetsClient:
    return RulesetsClient(quick_transport())


def listed(*details: dict[str, Any]) -> None:
    """GitHub lists these rulesets on one page, and gives each in full."""
    summaries = [{"id": d["id"], "name": d["name"], "target": d["target"]} for d in details]
    respx.get(RULESETS).mock(return_value=httpx.Response(200, json=summaries))
    for detail in details:
        answer = httpx.Response(200, json=detail)
        respx.get(f"{RULESETS}/{detail['id']}").mock(return_value=answer)


@respx.mock
def test_each_branch_ruleset_is_read_in_full_as_github_gives_it(api: RulesetsClient) -> None:
    listed(DETAIL)
    assert api.rulesets("acme", "api") == [
        RulesetData(
            7,
            "treepos branch: main",
            "branch",
            "active",
            ("refs/heads/main",),
            ("refs/heads/old",),
            {"deletion": {}, "pull_request": {"required_approving_review_count": 1}},
            (ADMIN,),
        )
    ]


@respx.mock
def test_bypass_actors_github_doesnt_give_are_read_as_none(api: RulesetsClient) -> None:
    listed({k: v for k, v in DETAIL.items() if k != "bypass_actors"})
    assert api.rulesets("acme", "api")[0].bypass is None


@pytest.mark.parametrize("needed", ["name", "target", "enforcement"])
@respx.mock
def test_a_ruleset_without_its_name_target_or_enforcement_is_an_api_error(
    api: RulesetsClient, needed: str
) -> None:
    listed(DETAIL)
    lacking = {k: v for k, v in DETAIL.items() if k != needed}
    respx.get(f"{RULESETS}/7").mock(return_value=httpx.Response(200, json=lacking))
    with pytest.raises(ApiError, match=f"lacks its {needed}"):
        api.rulesets("acme", "api")


@respx.mock
def test_a_listing_that_isnt_a_list_is_an_api_error(api: RulesetsClient) -> None:
    respx.get(RULESETS).mock(return_value=httpx.Response(200, json={"message": "?"}))
    with pytest.raises(ApiError, match="isn't a list"):
        api.rulesets("acme", "api")


@respx.mock
def test_a_ruleset_is_created_with_the_body_given(api: RulesetsClient) -> None:
    route = respx.post(RULESETS).mock(return_value=httpx.Response(201, json=DETAIL))
    api.create_ruleset("acme", "api", BODY)
    assert sent(route) == BODY


@respx.mock
def test_a_ruleset_is_replaced_and_deleted_by_its_id(api: RulesetsClient) -> None:
    put = respx.put(f"{RULESETS}/7").mock(return_value=httpx.Response(200, json=DETAIL))
    delete = respx.delete(f"{RULESETS}/7").mock(return_value=httpx.Response(204))
    api.update_ruleset("acme", "api", 7, BODY)
    api.delete_ruleset("acme", "api", 7)
    assert sent(put) == BODY
    assert delete.called
