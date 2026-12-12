"""Building the catalogue: every kind, compiled, and what one kind says of another."""

from typing import Any

import pytest

from treepos.framework.catalogue import Catalogue
from treepos.framework.errors import DefinitionError
from treepos.framework.kind import Kind, Role
from treepos.framework.spec import Spec


class Gadget(Spec):
    name: str


def gadget(name: str = "gadget", **more: Any) -> Kind[Gadget]:
    return Kind(name=name, role=Role.OBJECT, spec=Gadget, **more)


def test_each_kind_is_read_by_its_name() -> None:
    catalogue = Catalogue.build([gadget()])
    assert catalogue.kinds == ("gadget",)
    assert catalogue.definition("gadget").spec is Gadget
    assert ("gadget" in catalogue, "widget" in catalogue) == (True, False)


@pytest.mark.parametrize(
    ("kinds", "problem"),
    [
        ([gadget(), gadget()], "gadget is declared twice"),
        ([gadget("Gadget")], "isn't a kind name"),
    ],
)
def test_a_catalogue_declared_wrongly_is_refused(kinds: list[Kind[Any]], problem: str) -> None:
    with pytest.raises(DefinitionError, match=problem):
        Catalogue.build(kinds)


def test_the_catalogue_knows_which_kinds_are_nodes() -> None:
    catalogue = Catalogue.build([gadget("realm", node=True), gadget()])
    assert (catalogue.is_node("realm"), catalogue.is_node("gadget")) == (True, False)


SOURCE = Kind(name="source", role=Role.CONTRACT, spec=Gadget)
LIST = Kind(name="source/list", role=Role.VALUE, spec=Gadget)


def test_the_catalogue_knows_a_contract_and_its_implementations() -> None:
    catalogue = Catalogue.build([SOURCE, LIST])
    assert catalogue.role("source") is Role.CONTRACT
    assert catalogue.implementations("source") == ("source/list",)
    assert catalogue.implementations("source/list") == ()


def test_a_contract_may_have_no_implementation_yet() -> None:
    assert Catalogue.build([SOURCE]).implementations("source") == ()
