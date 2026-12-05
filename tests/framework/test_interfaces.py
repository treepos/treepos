"""An interface: a contract, and the implementations that fill it."""

from typing import Annotated, Any

import pytest

from treepos.framework.catalogue import Catalogue
from treepos.framework.errors import DefinitionError
from treepos.framework.holds import Held, Holds
from treepos.framework.kind import Kind, Role
from treepos.framework.many import Many
from treepos.framework.spec import Spec


class Source(Spec):
    """What every source has."""

    label: str | None = None


class ListSource(Source):
    members: tuple[str, ...] = ()


class Stray(Spec):
    members: tuple[str, ...] = ()


CONTRACT = Kind(name="source", role=Role.CONTRACT, spec=Source)


def implementation(spec: type[Spec] = ListSource, name: str = "source/list") -> Kind[Any]:
    return Kind(name=name, role=Role.VALUE, spec=spec)


def test_the_catalogue_knows_a_contract_and_its_implementations() -> None:
    catalogue = Catalogue.build([CONTRACT, implementation()])
    assert catalogue.role("source") is Role.CONTRACT
    assert catalogue.implementations("source") == ("source/list",)
    assert catalogue.implementations("source/list") == ()


def test_a_contract_may_have_no_implementation_yet() -> None:
    assert Catalogue.build([CONTRACT]).implementations("source") == ()


@pytest.mark.parametrize(
    ("kinds", "problem"),
    [
        ([implementation()], "implements source, which is no contract"),
        ([CONTRACT, implementation(Stray)], "its spec must extend source's"),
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


class Redefined(Holder):
    gadget: Annotated[Held | None, Holds("widget")] = None  # type: ignore[assignment]


GADGET = Kind(name="gadget", role=Role.OBJECT, spec=Stray)
WIDGET = Kind(name="widget", role=Role.OBJECT, spec=Stray)
HOLDER = Kind(name="holder", role=Role.CONTRACT, spec=Holder)


def test_an_implementation_holds_what_its_contract_holds_and_its_own_fields_beside() -> None:
    Catalogue.build([HOLDER, implementation(HolderList, "holder/list"), GADGET])


def test_an_implementation_holding_other_kinds_in_a_contract_field_is_refused() -> None:
    with pytest.raises(DefinitionError, match="gadget holds what its contract's gadget does"):
        Catalogue.build([HOLDER, implementation(Redefined, "holder/odd"), GADGET, WIDGET])


class Pair(Spec):
    gadget: Annotated[Held | None, Holds("gadget", "widget")] = None


class PairReversed(Pair):
    gadget: Annotated[Held | None, Holds("widget", "gadget")] = None  # type: ignore[assignment]


def test_an_implementation_may_list_its_contracts_held_kinds_in_any_order() -> None:
    pair = Kind(name="pair", role=Role.CONTRACT, spec=Pair)
    Catalogue.build([pair, implementation(PairReversed, "pair/reversed"), GADGET, WIDGET])
