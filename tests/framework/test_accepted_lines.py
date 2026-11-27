"""What a holder accepts, checked across the catalogue."""

from typing import Annotated, Any

import pytest

from treepos.framework.catalogue import Catalogue
from treepos.framework.errors import DefinitionError
from treepos.framework.holds import Held, Holds
from treepos.framework.kind import Kind, Role, Version
from treepos.framework.many import Many
from treepos.framework.spec import Spec


class Gadget(Spec):
    name: str = ""


def gadget(
    name: str = "gadget", role: Role = Role.OBJECT, contract: str | None = None
) -> Kind[Any]:
    version = Version[Gadget, Gadget](line="0.1", spec=Gadget, contract=contract)
    return Kind(name=name, role=role, model=Gadget, versions=(version,))


class Shelf(Spec):
    items: Annotated[Many[Held], Holds("gadget")] = ()


class NamedShelf(Spec):
    items: Annotated[Many[Held], Holds("gadget/blue")] = ()


def shelf(model: type[Spec], held: str, *lines: str) -> Kind[Any]:
    version = Version[Any, Any](line="0.1", spec=model, accepts={"items": {held: lines}})
    return Kind(name="shelf", role=Role.OBJECT, model=model, versions=(version,))


@pytest.mark.parametrize(
    ("kinds", "problem"),
    [
        ([shelf(Shelf, "gadget", "0.1")], "shelf 0.1 items accepts gadget, which is no kind"),
        (
            [shelf(Shelf, "gadget", "0.2"), gadget()],
            r"shelf 0\.1 items accepts gadget 0\.2, which gadget doesn't declare",
        ),
        (
            [
                shelf(NamedShelf, "gadget/blue", "0.1"),
                gadget(role=Role.CONTRACT),
                gadget("gadget/blue", Role.VALUE, contract="0.1"),
            ],
            "shelf 0.1 items accepts gadget/blue: accept its contract, gadget",
        ),
    ],
    ids=["no kind", "undeclared line", "an implementation by name"],
)
def test_a_holder_accepts_only_declared_lines_of_kinds_it_may_name(
    kinds: list[Kind[Any]], problem: str
) -> None:
    with pytest.raises(DefinitionError, match=problem):
        Catalogue.build(kinds)


def test_a_holder_accepting_declared_lines_builds() -> None:
    Catalogue.build([shelf(Shelf, "gadget", "0.1"), gadget()])
