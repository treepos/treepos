"""An interface: a contract, and the implementations that fill it."""

from typing import Annotated, Any

import pytest

from treepos.core.versions import Line, SemVer
from treepos.framework.catalogue import Catalogue
from treepos.framework.errors import DefinitionError
from treepos.framework.holds import Held, Holds
from treepos.framework.kind import Implements, Kind, Role, Version
from treepos.framework.many import Many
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


class Holder(Spec):
    """A contract whose spec holds a gadget, as every ref holds a renderer."""

    gadget: Annotated[Held | None, Holds("gadget")] = None


class HolderList(Holder):
    others: Annotated[Many[Held], Holds("gadget")] = ()


GADGET = Kind(
    name="gadget",
    role=Role.OBJECT,
    model=Stray,
    versions=(Version(line="0.1", spec=Stray), Version(line="0.2", spec=Stray)),
)


def holder_contract() -> Kind[Holder]:
    version = Version[Holder, Holder](
        line="0.1", spec=Holder, accepts={"gadget": {"gadget": ("0.1",)}}
    )
    return Kind(name="holder", role=Role.CONTRACT, model=Holder, versions=(version,))


def holder_list(**accepts: dict[str, tuple[str, ...]]) -> Kind[HolderList]:
    version = Version[HolderList, HolderList](
        line="0.1", spec=HolderList, contract="0.1", accepts=accepts
    )
    return Kind(name="holder/list", role=Role.VALUE, model=HolderList, versions=(version,))


def test_an_implementation_takes_what_its_contract_line_accepts_in_the_contracts_fields() -> None:
    catalogue = Catalogue.build(
        [holder_list(others={"gadget": ("0.2",)}), holder_contract(), GADGET]
    )
    accepts = catalogue.definition("holder/list", SemVer.parse("0.1.0")).accepts
    assert accepts == {
        "gadget": {"gadget": frozenset({Line(0, 1)})},
        "others": {"gadget": frozenset({Line(0, 2)})},
    }


def test_an_implementation_restating_what_a_contract_field_accepts_is_refused() -> None:
    with pytest.raises(DefinitionError, match="gadget is its contract's"):
        Catalogue.build(
            [
                holder_contract(),
                holder_list(gadget={"gadget": ("0.1",)}, others={"gadget": ("0.1",)}),
                GADGET,
            ]
        )


def test_an_implementation_still_says_what_its_own_fields_accept() -> None:
    with pytest.raises(DefinitionError, match=r"\['others'\]"):
        Catalogue.build([holder_contract(), holder_list(), GADGET])


class Holder0_2(Holder):
    pass


def holder_contract_of_two_lines() -> Kind[Holder]:
    versions = (
        Version[Any, Holder](line="0.1", spec=Holder, accepts={"gadget": {"gadget": ("0.1",)}}),
        Version[Any, Holder](
            line="0.2",
            spec=Holder0_2,
            to_model=lambda s: s,
            accepts={"gadget": {"gadget": ("0.2",)}},
        ),
    )
    return Kind(name="holder", role=Role.CONTRACT, model=Holder, versions=versions)


class HolderList0_2(Holder0_2):
    others: Annotated[Many[Held], Holds("gadget")] = ()


def test_each_implementation_line_takes_what_the_contract_line_it_implements_accepts() -> None:
    versions = (
        Version[Any, Any](
            line="0.1",
            spec=HolderList,
            contract="0.1",
            to_model=lambda s: s,
            accepts={"others": {"gadget": ("0.1",)}},
        ),
        Version[Any, Any](
            line="0.2",
            spec=HolderList0_2,
            contract="0.2",
            to_model=lambda s: s,
            accepts={"others": {"gadget": ("0.1",)}},
        ),
    )
    implementation = Kind(name="holder/list", role=Role.VALUE, model=HolderList, versions=versions)
    catalogue = Catalogue.build([implementation, holder_contract_of_two_lines(), GADGET])
    for line, inherited in (("0.1.0", Line(0, 1)), ("0.2.0", Line(0, 2))):
        accepts = catalogue.definition("holder/list", SemVer.parse(line)).accepts
        assert accepts["gadget"] == {"gadget": frozenset({inherited})}


@pytest.mark.parametrize(
    ("contract_kinds", "problem"),
    [
        ([], "which is no contract"),
        ([holder_contract], "holder 0.2, which holder doesn't declare"),
    ],
    ids=["no contract", "no such line"],
)
def test_an_implementation_holding_objects_names_a_missing_contract_line_before_anything_else(
    contract_kinds: list[Any], problem: str
) -> None:
    version = Version[HolderList, HolderList](line="0.1", spec=HolderList, contract="0.2")
    implementation = Kind(
        name="holder/list", role=Role.VALUE, model=HolderList, versions=(version,)
    )
    with pytest.raises(DefinitionError, match=problem):
        Catalogue.build([implementation, *(make() for make in contract_kinds), GADGET])


class Redefined(Holder):
    gadget: Annotated[Held | None, Holds("widget")] = None  # type: ignore[assignment]


def test_an_implementation_holding_other_kinds_in_a_contract_field_is_refused() -> None:
    version = Version[Redefined, Redefined](line="0.1", spec=Redefined, contract="0.1")
    implementation = Kind(name="holder/odd", role=Role.VALUE, model=Redefined, versions=(version,))
    widget = Kind(
        name="widget", role=Role.OBJECT, model=Stray, versions=(Version(line="0.1", spec=Stray),)
    )
    with pytest.raises(DefinitionError, match="gadget holds what its contract's gadget does"):
        Catalogue.build([holder_contract(), implementation, GADGET, widget])
