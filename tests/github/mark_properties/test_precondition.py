"""The definition's precondition: none defined yet."""

from treepos.github.mark_properties.definitions import DEFINITIONS
from treepos.github.mark_properties.model import ADDRESS, MarkProperties
from treepos.github.mark_properties.operations import DefineMarkProperties
from treepos.github.mark_properties.precondition import unmet

DEFINE = DefineMarkProperties(DEFINITIONS)


def test_it_holds_while_the_org_defines_none() -> None:
    assert unmet(DEFINE, {}) is None
    assert unmet(DEFINE, {ADDRESS: MarkProperties()}) is None


def test_it_doesnt_hold_once_the_org_defines_them() -> None:
    assert unmet(DEFINE, {ADDRESS: MarkProperties(DEFINITIONS)}) is not None
