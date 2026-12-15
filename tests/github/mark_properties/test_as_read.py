"""The mark properties an org defines: none, all, or a set changed by hand."""

from dataclasses import replace

import pytest

from treepos.github.mark_properties.as_read import ChangedByHand, as_read
from treepos.github.mark_properties.definitions import DEFINITIONS, Definition
from treepos.github.mark_properties.model import ADDRESS, MarkProperties

OTHER = Definition("team", "string")
OLD_TREE = Definition("treepos_tree", "string")  # what an older treepos defined, and still may be


def test_none_of_them_is_none_whatever_else_is_defined() -> None:
    assert as_read([OTHER]) == {}


def test_every_one_as_defined_is_the_set() -> None:
    assert as_read([*DEFINITIONS, OTHER]) == {ADDRESS: MarkProperties()}


def test_an_org_that_still_defines_an_old_trees_property_has_the_set() -> None:
    assert as_read([*DEFINITIONS, OLD_TREE]) == {ADDRESS: MarkProperties()}


def test_an_org_defining_only_an_old_trees_property_has_none_of_them() -> None:
    assert as_read([OLD_TREE]) == {}


@pytest.mark.parametrize(
    "defined",
    [DEFINITIONS[1:], (replace(DEFINITIONS[0], required=True), *DEFINITIONS[1:])],
    ids=["one missing", "one defined otherwise"],
)
def test_one_missing_or_defined_otherwise_was_changed_by_hand(
    defined: tuple[Definition, ...],
) -> None:
    with pytest.raises(ChangedByHand, match=f"^mark properties {DEFINITIONS[0].name} are"):
        as_read(defined)
