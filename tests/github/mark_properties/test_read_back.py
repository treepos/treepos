"""The definition read back from the plan format, exactly as written, and nothing else."""

import pytest

from treepos.core.json import JSON
from treepos.framework.described import Described
from treepos.framework.plan_error import PlanError
from treepos.github.mark_properties.model import Definition
from treepos.github.mark_properties.operations import DefineMarkProperties
from treepos.github.mark_properties.read_back import read_back

TARGET: dict[str, JSON] = {"kind": "mark_properties", "org": "acme"}
ABSENT: dict[str, JSON] = {"absent": True}
TEAM: dict[str, JSON] = {
    "name": "team",
    "value_type": "string",
    "allowed_values": None,
    "values_editable_by": "org_actors",
    "required": False,
    "default_value": None,
}
TIER: dict[str, JSON] = {
    "name": "tier",
    "value_type": "single_select",
    "allowed_values": ["gold", "silver"],
    "values_editable_by": "org_and_repo_actors",
    "required": True,
    "default_value": "gold",
}
DEFINE = Described("define", TARGET, ABSENT, {"definitions": [TEAM, TIER]})


def test_a_definition_as_written_is_read_back() -> None:
    assert read_back(DEFINE, "acme") == DefineMarkProperties(
        (
            Definition("team", "string"),
            Definition(
                "tier", "single_select", ("gold", "silver"), "org_and_repo_actors", True, "gold"
            ),
        )
    )


@pytest.mark.parametrize(
    "described",
    [
        Described("define", {**TARGET, "org": "other"}, ABSENT, DEFINE.changes),
        Described("define", {**TARGET, "kind": "team"}, ABSENT, DEFINE.changes),
        Described("delete", TARGET, ABSENT, DEFINE.changes),
        Described("define", TARGET, {}, DEFINE.changes),
        Described("define", TARGET, ABSENT, {}),
        Described("define", TARGET, ABSENT, {**DEFINE.changes, "a": 1}),
        Described("define", TARGET, ABSENT, {"definitions": "team"}),
    ],
    ids=[
        "another org",
        "another kind",
        "another op",
        "no precondition",
        "no definitions",
        "another change",
        "definitions not a list",
    ],
)
def test_anything_else_is_refused(described: Described) -> None:
    with pytest.raises(PlanError):
        read_back(described, "acme")


@pytest.mark.parametrize(
    "malformed",
    [
        "team",
        {"name": "team"},
        {**TEAM, "extra": 1},
        {**TEAM, "name": 7},
        {**TEAM, "required": "no"},
        {**TIER, "allowed_values": [1]},
        {**TIER, "allowed_values": "gold"},
    ],
    ids=["not a mapping", "a key short", "a key over", "name", "required", "values", "one value"],
)
def test_a_definition_that_is_malformed_is_refused(malformed: JSON) -> None:
    with pytest.raises(PlanError):
        read_back(Described("define", TARGET, ABSENT, {"definitions": [malformed]}), "acme")
