"""An interface: a contract, and the implementations that fill it."""

from typing import Any

import pytest

from treepos.core.versions import Line, SemVer
from treepos.framework.catalogue import Catalogue
from treepos.framework.errors import DefinitionError
from treepos.framework.kind import Implements, Kind, Role, Version
from treepos.framework.spec import Spec


class Source(Spec):
    """What every source has, in the contract's 0.1."""

    label: str | None = None


class Source0_2(Source):
    owner: str | None = None


class ListSource(Source):
    members: tuple[str, ...] = ()


class Stray(Spec):
    members: tuple[str, ...] = ()


def contract(*lines: str) -> Kind[Source]:
    specs = {"0.1": Source, "0.2": Source0_2}
    versions = tuple(
        Version[Any, Source](line=line, spec=specs[line], to_model=lambda s: s) for line in lines
    )
    return Kind(name="source", role=Role.CONTRACT, model=Source, versions=versions)


def implementation(
    *lines: tuple[str, str],
    spec: type[Spec] = ListSource,
    model: type[Spec] | None = None,
) -> Kind[Any]:
    versions = tuple(
        Version[Any, Any](line=line, spec=spec, contract=fills, to_model=lambda s: s)
        for line, fills in lines
    )
    return Kind(
        name="source/list",
        role=Role.VALUE,
        model=model or spec,
        versions=versions,
    )


def test_each_line_of_an_implementation_names_the_contract_line_it_implements() -> None:
    listed = implementation(("0.1", "0.1"), ("0.2", "0.1"))  # a new line, the same contract
    catalogue = Catalogue.build([contract("0.1", "0.2"), listed])
    definition = catalogue.definition("source/list", SemVer.parse("0.2.0"))
    assert definition.contract == Implements("source", Line(0, 1))


def test_the_catalogue_knows_a_contract_and_its_implementations() -> None:
    catalogue = Catalogue.build([contract("0.1"), implementation(("0.1", "0.1"))])
    assert catalogue.role("source") is Role.CONTRACT
    assert catalogue.implementations("source") == ("source/list",)
    assert catalogue.implementations("source/list") == ()


def test_a_contract_may_have_no_implementation_yet() -> None:
    assert Catalogue.build([contract("0.1")]).implementations("source") == ()


@pytest.mark.parametrize(
    ("kinds", "problem"),
    [
        ([implementation(("0.1", "0.1"))], "implements source, which is no contract"),
        ([contract("0.1"), implementation(("0.1", "0.2"))], r"implements source 0\.2, which"),
        (
            [contract("0.1"), implementation(("0.1", "0.1"), spec=Stray)],
            r"its spec must extend source 0\.1's",
        ),
        (
            [contract("0.1"), implementation(("0.1", "0.1"), model=Stray)],
            "its model must extend source's",
        ),
    ],
)
def test_an_interface_declared_wrongly_is_refused(kinds: list[Kind[Any]], problem: str) -> None:
    with pytest.raises(DefinitionError, match=problem):
        Catalogue.build(kinds)
