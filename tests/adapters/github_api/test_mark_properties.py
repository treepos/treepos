"""An org's mark properties over GitHub's API: the reader and writer, run over a fake of the
client protocol, against the mark properties contract and for what's particular to GitHub's API."""

from collections.abc import Iterable

import pytest
from tests.contracts.mark_properties import ORG, TEAM, TIER, MarkPropertiesContract
from tests.support.api_errors import bad_gateway, forbidden
from tests.support.fake_github_api.mark_properties import FakeMarkPropertiesApi
from tests.support.fake_github_api.shared import SharedFake

from treepos.adapters.github_api.mark_properties import MarkPropertiesReader, MarkPropertiesWriter
from treepos.github.mark_properties.model import Definition, MarkProperties
from treepos.github.mark_properties.operations import DefineMarkProperties, MarkPropertiesOperation
from treepos.ports.github import Reader, ReadError, Writer, WriteRefused


class TestApiMarkProperties(MarkPropertiesContract):
    def make(
        self, defined: Iterable[Definition]
    ) -> tuple[Reader[MarkProperties], Writer[MarkPropertiesOperation]]:
        api = FakeMarkPropertiesApi(SharedFake(ORG))
        api.shared.github.properties(ORG).update({d.name: d for d in defined})
        return MarkPropertiesReader(api), MarkPropertiesWriter(api)


def test_a_read_that_fails_is_a_read_error() -> None:
    api = FakeMarkPropertiesApi(SharedFake(ORG))
    api.shared.fail(bad_gateway())
    with pytest.raises(ReadError, match="502"):
        MarkPropertiesReader(api).read(ORG)


def test_it_writes_exactly_the_definitions_the_operation_carries() -> None:
    api = FakeMarkPropertiesApi(SharedFake(ORG))
    MarkPropertiesWriter(api).run(ORG, DefineMarkProperties((TIER, TEAM)))
    assert api.shared.writes == [("define_properties", ORG, (TIER, TEAM))]


def test_a_refused_definition_is_a_write_refused() -> None:
    api = FakeMarkPropertiesApi(SharedFake(ORG))
    api.shared.fail(forbidden())
    with pytest.raises(WriteRefused, match="403"):
        MarkPropertiesWriter(api).run(ORG, DefineMarkProperties((TEAM,)))
