"""The org's custom property definitions, read and defined."""

import httpx
import pytest
import respx
from tests.support.github_answers import (
    API,
)
from tests.support.githubkit_client import quick_transport, sent

from treepos.adapters.github_api.githubkit_api.mark_properties import MarkPropertiesClient
from treepos.github.mark_properties.model import Definition


@pytest.fixture
def api() -> MarkPropertiesClient:
    return MarkPropertiesClient(quick_transport())


@respx.mock
def test_property_definitions_are_read_leaving_unsaid_fields_none(
    api: MarkPropertiesClient,
) -> None:
    listed = [
        {
            "property_name": "tier",
            "value_type": "single_select",
            "required": False,
            "allowed_values": ["gold", "silver"],
            "values_editable_by": "org_actors",
        },
        {"property_name": "team", "value_type": "string"},
    ]
    respx.get(f"{API}/orgs/acme/properties/schema").mock(
        return_value=httpx.Response(200, json=listed)
    )
    assert api.property_definitions("acme") == [
        Definition("tier", "single_select", ("gold", "silver")),
        Definition("team", "string", values_editable_by=None, required=None),  # GitHub didn't say
    ]


@respx.mock
def test_property_definitions_are_defined_as_their_definitions_say(
    api: MarkPropertiesClient,
) -> None:
    defined = respx.patch(f"{API}/orgs/acme/properties/schema").mock(
        return_value=httpx.Response(200, json=[])
    )
    api.define_properties("acme", (Definition("tier", "single_select", ("gold", "silver")),))
    assert sent(defined) == {
        "properties": [
            {
                "property_name": "tier",
                "value_type": "single_select",
                "required": False,
                "values_editable_by": "org_actors",
                "allowed_values": ["gold", "silver"],
            }
        ]
    }


@respx.mock
def test_a_definition_with_a_default_sends_it(api: MarkPropertiesClient) -> None:
    defined = respx.patch(f"{API}/orgs/acme/properties/schema").mock(
        return_value=httpx.Response(200, json=[])
    )
    api.define_properties("acme", (Definition("team", "string", required=True, default_value="x"),))
    assert sent(defined) == {
        "properties": [
            {
                "property_name": "team",
                "value_type": "string",
                "required": True,
                "values_editable_by": "org_actors",
                "default_value": "x",
            }
        ]
    }
