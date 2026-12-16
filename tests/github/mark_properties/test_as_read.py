"""The mark properties an org defines, read as the type says: none, all, or a set changed by
hand."""

from dataclasses import replace

import pytest

from treepos.framework.object_type import Unreadable
from treepos.github.mark_properties.as_read import as_read
from treepos.github.mark_properties.definitions import DEFINITIONS
from treepos.github.mark_properties.model import Definition, MarkProperties

OTHER = Definition("team", "string")
OLD_TREE = Definition("treepos_tree", "string")  # what an older treepos defined, and still may be


def test_none_of_them_is_none_whatever_else_is_defined() -> None:
    assert as_read(MarkProperties((OTHER,))) == MarkProperties()


def test_an_org_defining_nothing_has_none_of_them() -> None:
    assert as_read(MarkProperties()) == MarkProperties()


def test_every_one_as_defined_is_the_set_in_any_order_and_whatever_else_is_defined() -> None:
    defined = MarkProperties((OTHER, *reversed(DEFINITIONS), OLD_TREE))
    assert as_read(defined) == MarkProperties(DEFINITIONS)


def test_an_org_defining_only_an_old_trees_property_has_none_of_them() -> None:
    assert as_read(MarkProperties((OLD_TREE,))) == MarkProperties()


@pytest.mark.parametrize(
    "defined",
    [
        DEFINITIONS[1:],
        (replace(DEFINITIONS[0], required=True), *DEFINITIONS[1:]),
        (replace(DEFINITIONS[0], required=None), *DEFINITIONS[1:]),
        (replace(DEFINITIONS[0], values_editable_by="org_and_repo_actors"), *DEFINITIONS[1:]),
        (*DEFINITIONS[:3], replace(DEFINITIONS[3], allowed_values=("1", "2"))),
    ],
    ids=["one missing", "one required", "one unsaid", "repo actors may set one", "values changed"],
)
def test_one_missing_or_defined_otherwise_was_changed_by_hand(
    defined: tuple[Definition, ...],
) -> None:
    changed = [d.name for d in DEFINITIONS if d not in defined]
    with pytest.raises(Unreadable, match=f"^mark properties {', '.join(changed)} are missing"):
        as_read(MarkProperties(defined))
