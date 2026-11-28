"""What every reader and writer of treepos's mark properties keeps: GitHub's rules for them.

A test marked `unverified` states a rule research doesn't record from GitHub's docs, to confirm
against a sandbox org; the rest are rules research records.
"""

import pytest

from treepos.github.mark_properties.model import ADDRESS, MarkProperties
from treepos.github.mark_properties.operations import (
    DefineMarkProperties,
    MarkPropertiesOperation,
)
from treepos.github.repository.marks import PROPERTIES
from treepos.ports.github import Reader, ReadError, Writer

ORG = "acme"


class MarkPropertiesContract:
    org = ORG  # the org it's run in: a sandbox's run sets its own

    def make(
        self, defined: frozenset[str]
    ) -> tuple[Reader[MarkProperties], Writer[MarkPropertiesOperation]]:
        """A reader and a writer over org `self.org`, which defines these custom properties."""
        raise NotImplementedError

    def test_an_org_that_defines_none_of_them_reads_as_none(self) -> None:
        reader, _ = self.make(frozenset({"team"}))
        assert reader.read(self.org) == {}

    def test_an_org_that_defines_them_all_reads_as_one_set(self) -> None:
        reader, _ = self.make(frozenset(PROPERTIES))
        assert reader.read(self.org) == {ADDRESS: MarkProperties()}

    def test_some_defined_without_the_others_is_a_read_error_never_none(self) -> None:
        reader, _ = self.make(frozenset(PROPERTIES[:2]))
        with pytest.raises(ReadError):
            reader.read(self.org)

    def test_an_org_that_cant_be_read_is_a_read_error(self) -> None:
        reader, _ = self.make(frozenset())
        with pytest.raises(ReadError):
            reader.read("no-such-org")

    def test_defining_them_defines_every_one(self) -> None:
        reader, writer = self.make(frozenset())
        writer.run(self.org, DefineMarkProperties())
        assert reader.read(self.org) == {ADDRESS: MarkProperties()}

    def test_defining_them_where_one_is_defined_defines_every_one(self) -> None:
        reader, writer = self.make(frozenset(PROPERTIES[:1]))
        writer.run(self.org, DefineMarkProperties())  # GitHub's call creates or updates
        assert reader.read(self.org) == {ADDRESS: MarkProperties()}
