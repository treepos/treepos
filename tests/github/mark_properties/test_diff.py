"""The mark properties' diff: defined where there are none, never removed."""

from tests.support.repo import RUN

from treepos.github.mark_properties.definitions import DEFINITIONS
from treepos.github.mark_properties.diff import diff, remove
from treepos.github.mark_properties.model import MarkProperties
from treepos.github.mark_properties.operations import DefineMarkProperties

WANTED = MarkProperties(DEFINITIONS)


def test_an_org_with_none_defines_them() -> None:
    assert diff(WANTED, MarkProperties()) == (DefineMarkProperties(DEFINITIONS),)


def test_an_org_whose_properties_were_never_read_defines_them() -> None:
    assert diff(WANTED, None) == (DefineMarkProperties(DEFINITIONS),)


def test_an_org_that_defines_them_changes_nothing() -> None:
    assert diff(WANTED, WANTED) == ()


def test_they_are_never_removed_as_that_would_clear_every_repos_marks() -> None:
    assert remove([WANTED], RUN) == ()
