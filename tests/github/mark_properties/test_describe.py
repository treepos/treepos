"""The definition as the plan format writes it: in the org, expecting none defined, with each
definition it makes."""

from treepos.framework.described import Described
from treepos.github.mark_properties.describe import describe
from treepos.github.mark_properties.model import Definition
from treepos.github.mark_properties.operations import DefineMarkProperties

TEAM = Definition("team", "string")
TIER = Definition("tier", "single_select", ("gold", "silver"), "org_and_repo_actors", True, "gold")
DEFINE = Described(
    "define",
    {"kind": "mark_properties", "org": "acme"},
    {"absent": True},
    {
        "definitions": [
            {
                "name": "team",
                "value_type": "string",
                "allowed_values": None,
                "values_editable_by": "org_actors",
                "required": False,
                "default_value": None,
            },
            {
                "name": "tier",
                "value_type": "single_select",
                "allowed_values": ["gold", "silver"],
                "values_editable_by": "org_and_repo_actors",
                "required": True,
                "default_value": "gold",
            },
        ]
    },
)


def test_it_names_the_org_expects_none_defined_and_lists_each_definition() -> None:
    assert describe(DefineMarkProperties((TEAM, TIER)), "acme") == DEFINE
