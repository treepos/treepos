"""The definition's precondition: none defined yet."""

from treepos.github.mark_properties.model import ADDRESS, MarkProperties
from treepos.github.mark_properties.operations import DefineMarkProperties
from treepos.github.mark_properties.precondition import unmet


def test_it_holds_only_while_the_org_defines_none() -> None:
    assert unmet(DefineMarkProperties(), {}) is None
    assert unmet(DefineMarkProperties(), {ADDRESS: MarkProperties()}) is not None
