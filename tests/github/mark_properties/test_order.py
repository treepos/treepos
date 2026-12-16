"""The definition provides what an operation writing a mark needs."""

from treepos.github.mark_properties.operations import DefineMarkProperties
from treepos.github.mark_properties.order import DEFINED, provides


def test_defining_them_provides_the_key_a_mark_needs() -> None:
    assert provides(DefineMarkProperties(())) == (DEFINED,) == (("mark_properties", "treepos"),)
