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
    version = Version[Shelf, Shelf](line="0.1", spec=Shelf, accepts={"gadget": lines})
    return Kind(name="shelf", role=Role.OBJECT, model=Shelf, versions=(version,))


class NamedShelf(Spec):
    gadgets: Annotated[Many[Held], Holds("gadget/blue")] = ()


def held_by_name() -> Kind[NamedShelf]:
    accepts = {"gadget/blue": ("0.1",)}
    version = Version[NamedShelf, NamedShelf](line="0.1", spec=NamedShelf, accepts=accepts)
    return Kind(name="shelf", role=Role.OBJECT, model=NamedShelf, versions=(version,))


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
    assert holder.accepts == {"gadget": frozenset({Line(0, 1), Line(0, 2)})}


@pytest.mark.parametrize(
    ("kinds", "problem"),
    [
        ([gadget("0.1"), gadget("0.1")], "gadget is declared twice"),
        ([gadget("0.1", "0.1")], r"gadget 0\.1 is declared twice"),
        ([gadget()], "gadget has no versions"),
        ([gadget("0.1", name="Gadget")], "isn't a kind name"),
        ([shelf("0.1")], "accepts gadget, which is no kind"),
        ([shelf("0.2"), gadget("0.1")], r"shelf 0\.1 accepts gadget 0\.2, which gadget doesn't"),
    ],
)
def test_a_catalogue_declared_wrongly_is_refused(kinds: list[Kind[Any]], problem: str) -> None:
    with pytest.raises(DefinitionError, match=problem):
        Catalogue.build(kinds)


def test_a_holder_never_accepts_an_implementation_by_name() -> None:
    line = Version[Gadget, Gadget](line="0.1", spec=Gadget)
    contract = Kind(name="gadget", role=Role.CONTRACT, model=Gadget, versions=(line,))
    implements = Version[Gadget, Gadget](line="0.1", spec=Gadget, contract="0.1")
    blue = Kind(name="gadget/blue", role=Role.VALUE, model=Gadget, versions=(implements,))
    with pytest.raises(DefinitionError, match="accepts gadget/blue: accept its contract, gadget"):
        Catalogue.build([held_by_name(), contract, blue])
