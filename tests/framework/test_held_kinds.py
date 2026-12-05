"""What a field holds, checked across the catalogue."""

from typing import Annotated, Any

import pytest

from treepos.framework.catalogue import Catalogue
from treepos.framework.errors import DefinitionError
from treepos.framework.holds import Held, Holds
from treepos.framework.kind import Kind, Role
from treepos.framework.many import Many
from treepos.framework.spec import Spec


class Gadget(Spec):
    name: str = ""


def gadget(name: str = "gadget", role: Role = Role.OBJECT) -> Kind[Any]:
    return Kind(name=name, role=role, spec=Gadget)


class Shelf(Spec):
    items: Annotated[Many[Held], Holds("gadget")] = ()


class NamedShelf(Spec):
    items: Annotated[Many[Held], Holds("gadget/blue")] = ()


def shelf(spec: type[Spec]) -> Kind[Any]:
    return Kind(name="shelf", role=Role.OBJECT, spec=spec)


@pytest.mark.parametrize(
    ("kinds", "problem"),
    [
        ([shelf(Shelf)], "shelf items holds gadget, which is no kind"),
        (
            [shelf(NamedShelf), gadget(role=Role.CONTRACT), gadget("gadget/blue", Role.VALUE)],
            "shelf items holds gadget/blue: hold its contract, gadget",
        ),
    ],
    ids=["no kind", "an implementation by name"],
)
def test_a_field_holds_only_kinds_it_may_name(kinds: list[Kind[Any]], problem: str) -> None:
    with pytest.raises(DefinitionError, match=problem):
        Catalogue.build(kinds)


def test_a_field_holding_a_kind_that_exists_builds() -> None:
    Catalogue.build([shelf(Shelf), gadget()])
