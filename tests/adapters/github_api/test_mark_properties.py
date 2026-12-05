"""treepos's mark properties over GitHub's API: the reader and writer, run over a fake of the
client protocol, against the mark properties contract and for what's particular to GitHub's API."""

from dataclasses import replace

import pytest
from tests.contracts.mark_properties import ORG, MarkPropertiesContract
from tests.support.api_errors import bad_gateway, forbidden
from tests.support.fake_github_api import FakeGitHubApi

from treepos.adapters.github_api.mark_properties import MarkPropertiesReader, MarkPropertiesWriter
from treepos.github.mark_properties.definitions import DEFINITIONS, Definition
from treepos.github.mark_properties.model import ADDRESS, MarkProperties
from treepos.github.mark_properties.operations import DefineMarkProperties, MarkPropertiesOperation
from treepos.ports.github import Reader, ReadError, Writer, WriteRefused

TREE, NODE, HANDLE, STATUS, FORMAT = DEFINITIONS


class TestApiMarkProperties(MarkPropertiesContract):
    def make(
        self, defined: frozenset[str]
    ) -> tuple[Reader[MarkProperties], Writer[MarkPropertiesOperation]]:
        api = FakeGitHubApi(ORG)
        api.github.properties(ORG).update(defined)
        return MarkPropertiesReader(api), MarkPropertiesWriter(api)


def defined_by_hand(*definitions: Definition) -> FakeGitHubApi:
    """The org with exactly these definitions, as someone may have set them."""
    api = FakeGitHubApi(ORG)
    for each in definitions:
        api.defined_as(ORG, each)
    return api


@pytest.mark.parametrize(
    "defined",
    [
        (TREE, NODE),
        (TREE, NODE, HANDLE, STATUS, replace(FORMAT, allowed_values=("1", "2"))),
        (replace(TREE, values_editable_by="org_and_repo_actors"), NODE, HANDLE, STATUS, FORMAT),
        (replace(TREE, required=None), NODE, HANDLE, STATUS, FORMAT),
    ],
    ids=["some missing", "a select's values changed", "repo actors may set one", "one unsaid"],
)
def test_a_definition_missing_or_changed_by_hand_is_a_read_error_never_none(
    defined: tuple[Definition, ...],
) -> None:
    with pytest.raises(ReadError, match="missing or defined otherwise"):
        MarkPropertiesReader(defined_by_hand(*defined)).read(ORG)


def test_another_property_the_org_defines_is_no_matter_to_reading_them_all() -> None:
    other = Definition("team", "string", values_editable_by="org_and_repo_actors")
    api = defined_by_hand(other, *DEFINITIONS)
    assert MarkPropertiesReader(api).read(ORG) == {ADDRESS: MarkProperties()}


def test_a_read_that_fails_is_a_read_error() -> None:
    api = FakeGitHubApi(ORG)
    api.fail(bad_gateway())
    with pytest.raises(ReadError, match="502"):
        MarkPropertiesReader(api).read(ORG)


def test_defining_them_is_one_call_defining_every_one_as_its_definition_says() -> None:
    api = FakeGitHubApi(ORG)
    MarkPropertiesWriter(api).run(ORG, DefineMarkProperties())
    assert api.writes == [("define_properties", ORG, DEFINITIONS)]


def test_a_refused_definition_is_a_write_refused() -> None:
    api = FakeGitHubApi(ORG)
    api.fail(forbidden())
    with pytest.raises(WriteRefused, match="403"):
        MarkPropertiesWriter(api).run(ORG, DefineMarkProperties())
