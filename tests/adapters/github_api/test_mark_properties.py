"""treepos's mark properties over GitHub's API: what the reader and writer ask the client
protocol, and make of it."""

from dataclasses import replace

import pytest

from treepos.adapters.github_api.api import ApiError
from treepos.adapters.github_api.mark_properties import MarkPropertiesReader, MarkPropertiesWriter
from treepos.github.mark_properties.definitions import DEFINITIONS, Definition
from treepos.github.mark_properties.model import ADDRESS, MarkProperties
from treepos.github.mark_properties.operations import DefineMarkProperties
from treepos.ports.github import ReadError, WriteRefused

OTHER = Definition("team", "string", values_editable_by="org_and_repo_actors")


class Recorded:
    def __init__(self, *defined: Definition, fails: bool = False) -> None:
        self.defined, self.fails, self.calls = list(defined), fails, list[object]()

    def property_definitions(self, org: str) -> list[Definition]:
        if self.fails:
            raise ApiError("GitHub answered 502: Bad Gateway", status=502)
        return self.defined

    def define_properties(self, org: str, definitions: tuple[Definition, ...]) -> None:
        if self.fails:
            raise ApiError("GitHub answered 403: Forbidden", status=403)
        self.calls.append(definitions)


def test_none_of_them_defined_reads_as_none_and_all_as_the_set() -> None:
    assert MarkPropertiesReader(Recorded(OTHER)).read("acme") == {}
    reader = MarkPropertiesReader(Recorded(OTHER, *DEFINITIONS))
    assert reader.read("acme") == {ADDRESS: MarkProperties()}


@pytest.mark.parametrize(
    "defined",
    [
        DEFINITIONS[:2],
        (*DEFINITIONS[:-1], replace(DEFINITIONS[-1], allowed_values=("1", "2"))),
        (replace(DEFINITIONS[0], values_editable_by="org_and_repo_actors"), *DEFINITIONS[1:]),
        (replace(DEFINITIONS[0], required=None), *DEFINITIONS[1:]),
    ],
    ids=["one missing", "a select's values changed", "repo actors may set it", "unsaid"],
)
def test_a_definition_missing_or_changed_by_hand_is_a_read_error_never_none(
    defined: tuple[Definition, ...],
) -> None:
    with pytest.raises(ReadError, match="missing or defined otherwise"):
        MarkPropertiesReader(Recorded(*defined)).read("acme")


def test_a_read_that_fails_is_a_read_error() -> None:
    with pytest.raises(ReadError, match="502"):
        MarkPropertiesReader(Recorded(fails=True)).read("acme")


def test_defining_them_defines_every_one_as_its_definition_says() -> None:
    api = Recorded()
    MarkPropertiesWriter(api).run("acme", DefineMarkProperties())
    assert api.calls == [DEFINITIONS]
    with pytest.raises(WriteRefused, match="403"):
        MarkPropertiesWriter(Recorded(fails=True)).run("acme", DefineMarkProperties())
