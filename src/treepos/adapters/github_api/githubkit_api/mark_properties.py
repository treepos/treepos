"""The org's custom property definitions, read and defined: the mark properties protocol over
githubkit."""

from typing import Any

from treepos.adapters.github_api.githubkit_api.answers import given, strings
from treepos.adapters.github_api.githubkit_api.transport import Transport
from treepos.github.mark_properties.model import Definition


class MarkPropertiesClient:
    """Fills `MarkPropertiesApi`."""

    def __init__(self, transport: Transport) -> None:
        self._t = transport

    def property_definitions(self, org: str) -> list[Definition]:
        orgs = self._t.rest.orgs
        listed = self._t.call(
            lambda: orgs.custom_properties_for_repos_get_organization_definitions(org).parsed_data
        )
        return [
            Definition(
                name=each.property_name,
                value_type=each.value_type,
                allowed_values=strings(each.allowed_values),
                values_editable_by=given(each.values_editable_by, str),
                required=given(each.required, bool),
                default_value=given(each.default_value, str),
            )
            for each in listed
        ]

    def define_properties(self, org: str, definitions: tuple[Definition, ...]) -> None:
        orgs = self._t.rest.orgs
        properties: list[Any] = [
            {
                "property_name": d.name,
                "value_type": d.value_type,
                **({} if d.required is None else {"required": d.required}),
                **(
                    {}
                    if d.values_editable_by is None
                    else {"values_editable_by": d.values_editable_by}
                ),
                **({"allowed_values": list(d.allowed_values)} if d.allowed_values else {}),
                **({} if d.default_value is None else {"default_value": d.default_value}),
            }
            for d in definitions
        ]
        self._t.call(
            lambda: orgs.custom_properties_for_repos_create_or_update_organization_definitions(
                org, properties=properties
            )
        )
