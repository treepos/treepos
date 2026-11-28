"""The definition as the plan format writes it: in the org, expecting none defined."""

from treepos.framework.described import Described
from treepos.github.mark_properties.describe import describe
from treepos.github.mark_properties.operations import DefineMarkProperties

DEFINE = Described("define", {"kind": "mark_properties", "org": "acme"}, {"absent": True}, {})


def test_it_names_the_org_and_expects_none_defined() -> None:
    assert describe(DefineMarkProperties(), "acme") == DEFINE
