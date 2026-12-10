"""The mark properties' diff: defined where there are none, never removed."""

from tests.support.repo import RUN

from treepos.github.mark_properties.diff import diff, remove
from treepos.github.mark_properties.model import MarkProperties
from treepos.github.mark_properties.operations import DefineMarkProperties


def test_an_org_with_none_defines_them_and_one_with_them_changes_nothing() -> None:
    assert diff(MarkProperties(), None) == (DefineMarkProperties(),)
    assert diff(MarkProperties(), MarkProperties()) == ()


def test_they_are_never_removed_as_that_would_clear_every_repos_marks() -> None:
    assert remove([MarkProperties()], RUN) == ()
