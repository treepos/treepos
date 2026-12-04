"""Building the catalogue: every kind's lines, and what one kind says of another."""

from typing import Annotated, Any

import pytest

from treepos.core.versions import Line, SemVer, VersionError
from treepos.framework.catalogue import Catalogue
from treepos.framework.errors import DefinitionError
from treepos.framework.holds import Held, Holds
from treepos.framework.kind import Kind, Role, Version
from treepos.framework.many import Many
from treepos.framework.spec import Spec


class Gadget(Spec):
    name: str


def gadget(*lines: str, name: str = "gadget") -> Kind[Gadget]:
    versions = tuple(Version[Gadget, Gadget](line=line, spec=Gadget) for line in lines)
    return Kind(name=name, role=Role.OBJECT, model=Gadget, versions=versions)


class Shelf(Spec):
    gadgets: Annotated[Many[Held], Holds("gadget")] = ()


def shelf(*lines: str) -> Kind[Shelf]:
    version = Version[Shelf, Shelf](line="0.1", spec=Shelf, accepts={"gadgets": {"gadget": lines}})
    return Kind(name="shelf", role=Role.OBJECT, model=Shelf, versions=(version,))


def test_each_version_is_read_by_its_own_line() -> None:
    catalogue = Catalogue.build([gadget("0.2", "0.1")])
    assert catalogue.kinds == ("gadget",)
    assert catalogue.definition("gadget", SemVer.parse("0.1.4")).line == Line(0, 1)
    assert catalogue.definition("gadget", SemVer.parse("0.2.0")).line == Line(0, 2)
    with pytest.raises(VersionError, match=r"needs schema 0\.3"):
        catalogue.definition("gadget", SemVer.parse("0.3.0"))


def test_a_holder_line_says_which_lines_of_each_held_kind_it_accepts() -> None:
    catalogue = Catalogue.build([shelf("0.1", "0.2"), gadget("0.1", "0.2")])
    holder = catalogue.definition("shelf", SemVer.parse("0.1.0"))
    assert holder.accepts == {"gadgets": {"gadget": frozenset({Line(0, 1), Line(0, 2)})}}


@pytest.mark.parametrize(
    ("kinds", "problem"),
    [
        ([gadget("0.1"), gadget("0.1")], "gadget is declared twice"),
        ([gadget("0.1", "0.1")], r"gadget 0\.1 is declared twice"),
        ([gadget()], "gadget has no versions"),
        ([gadget("0.1", name="Gadget")], "isn't a kind name"),
    ],
)
def test_a_catalogue_declared_wrongly_is_refused(kinds: list[Kind[Any]], problem: str) -> None:
    with pytest.raises(DefinitionError, match=problem):
        Catalogue.build(kinds)


def test_the_catalogue_knows_which_kinds_are_nodes() -> None:
    node = Kind(
        name="realm",
        role=Role.OBJECT,
        model=Gadget,
        node=True,
        versions=(Version[Gadget, Gadget](line="0.1", spec=Gadget),),
    )
    catalogue = Catalogue.build([node, gadget("0.1")])
    assert (catalogue.is_node("realm"), catalogue.is_node("gadget")) == (True, False)


def test_a_kinds_lines_are_listed_oldest_first() -> None:
    assert list(Catalogue.build([gadget("0.2", "0.1")]).lines("gadget")) == [Line(0, 1), Line(0, 2)]
