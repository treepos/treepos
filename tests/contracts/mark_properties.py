"""What every reader and writer of an org's mark properties keeps: GitHub's rules for custom
property definitions. It names arbitrary definitions, never treepos's: which an org should define,
and whether the ones it lists are those, are the object type's.

A test marked `unverified` states a rule research doesn't record from GitHub's docs, to confirm
against a sandbox org; the rest are rules research records.
"""

from collections.abc import Iterable
from dataclasses import replace

import pytest

from tests.contracts.settling import Settles
from treepos.github.mark_properties.model import ADDRESS, Definition, MarkProperties
from treepos.github.mark_properties.operations import (
    DefineMarkProperties,
    MarkPropertiesOperation,
)
from treepos.ports.github import Reader, ReadError, Writer, WriteRefused

ORG = "acme"
TEAM = Definition("team", "string")
TIER = Definition("tier", "single_select", ("gold", "silver"))
HIDDEN = Definition(
    "hidden", "string", values_editable_by="org_and_repo_actors", required=True, default_value="x"
)


class MarkPropertiesContract(Settles):
    org = ORG  # the org it's run in: a sandbox's run sets its own

    def make(
        self, defined: Iterable[Definition]
    ) -> tuple[Reader[MarkProperties], Writer[MarkPropertiesOperation]]:
        """A reader and a writer over org `self.org`, which defines these custom properties."""
        raise NotImplementedError

    def test_an_org_that_defines_none_reads_as_defining_none(self) -> None:
        reader, _ = self.make([])
        self.settled(lambda: self._reads(reader, []))

    def test_an_org_reads_each_definition_exactly_as_defined(self) -> None:
        reader, _ = self.make([TEAM, TIER, HIDDEN])
        self.settled(lambda: self._reads(reader, [TEAM, TIER, HIDDEN]))

    def test_an_org_that_cant_be_read_is_a_read_error(self) -> None:
        reader, _ = self.make([])
        with pytest.raises(ReadError):
            reader.read("no-such-org")

    def test_defining_them_defines_each_and_no_other(self) -> None:
        reader, writer = self.make([])
        writer.run(self.org, DefineMarkProperties((TEAM, TIER)))
        self.settled(lambda: self._reads(reader, [TEAM, TIER]))

    def test_defining_one_that_is_defined_already_replaces_it(self) -> None:
        reader, writer = self.make([TEAM, TIER])
        replaced = replace(TEAM, required=True, default_value="none")
        writer.run(self.org, DefineMarkProperties((replaced,)))  # GitHub's call creates or updates
        self.settled(lambda: self._reads(reader, [replaced, TIER]))

    def test_defining_a_required_one_with_no_default_value_is_refused(self) -> None:
        reader, writer = self.make([])
        with pytest.raises(WriteRefused):
            writer.run(self.org, DefineMarkProperties((replace(TEAM, required=True),)))
        self.settled(lambda: self._reads(reader, []))

    def _reads(self, reader: Reader[MarkProperties], defined: Iterable[Definition]) -> None:
        read = reader.read(self.org)
        assert list(read) == [ADDRESS]
        assert set(read[ADDRESS].defined) == set(defined)
