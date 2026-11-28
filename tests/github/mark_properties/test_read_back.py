"""The definition read back from the plan format, exactly as written, and nothing else."""

import pytest

from treepos.framework.described import Described
from treepos.framework.plan_error import PlanError
from treepos.github.mark_properties.operations import DefineMarkProperties
from treepos.github.mark_properties.read_back import read_back

DEFINE = Described("define", {"kind": "mark_properties", "org": "acme"}, {"absent": True}, {})


def test_a_definition_as_written_is_read_back() -> None:
    assert read_back(DEFINE, "acme") == DefineMarkProperties()


@pytest.mark.parametrize(
    "described",
    [
        Described("define", {"kind": "mark_properties", "org": "other"}, {"absent": True}, {}),
        Described("define", {"kind": "team", "org": "acme"}, {"absent": True}, {}),
        Described("delete", {"kind": "mark_properties", "org": "acme"}, {"absent": True}, {}),
        Described("define", {"kind": "mark_properties", "org": "acme"}, {}, {}),
        Described("define", {"kind": "mark_properties", "org": "acme"}, {"absent": True}, {"a": 1}),
    ],
    ids=["another org", "another kind", "another op", "no precondition", "a change"],
)
def test_anything_else_is_refused(described: Described) -> None:
    with pytest.raises(PlanError):
        read_back(described, "acme")
