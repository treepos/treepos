"""Compiling one line of a kind, which refuses a line declared wrongly."""

from typing import Annotated, Any

import pytest
from pydantic import ConfigDict

from treepos.core.versions import Line
from treepos.framework.compile import compile_kind
from treepos.framework.errors import DefinitionError
from treepos.framework.holds import Held, Holds
from treepos.framework.kind import Implements, Kind, Role, Version
from treepos.framework.many import Many
from treepos.framework.spec import Spec


class GadgetSpec0_1(Spec):
    name: str


class Gadget(Spec):
    name: str
    size: int


def from_0_1(spec: GadgetSpec0_1) -> Gadget:
    return Gadget(name=spec.name, size=1)


class Lax(Spec):
    model_config = ConfigDict(extra="allow")
    name: str


def from_lax(spec: Lax) -> Gadget:
    return Gadget(name=spec.name, size=1)


class Shelf(Spec):
    gadgets: Annotated[Many[Held], Holds("gadget")] = ()


class Drawer(Spec):
    inner: Shelf | None = None


class Cabinet(Spec):
    by_name: dict[str, Shelf]


class Empty(Spec):
    gadgets: Annotated[Many[Held], Holds()] = ()


class Pair(Spec):
    left: Annotated[Held | None, Holds("gadget")] = None
    right: Annotated[Held | None, Holds("gadget")] = None


def shelf_line(**accepts: tuple[str, ...]) -> Version[Shelf, Shelf]:
    return Version[Shelf, Shelf](line="0.1", spec=Shelf, accepts={"gadgets": accepts})


def compiled(
    model: type[Spec],
    version: Version[Any, Any],
    *,
    node: bool = False,
    role: Role = Role.OBJECT,
) -> Any:
    kind = Kind(name="thing", role=role, model=model, node=node, versions=(version,))
    return compile_kind(kind, version)


def test_a_line_keeps_its_spec_converter_and_what_each_field_accepts() -> None:
    definition = compiled(Shelf, shelf_line(gadget=("0.1", "0.2")))
    assert (definition.name, definition.line) == ("thing", Line(0, 1))
    assert definition.accepts == {"gadgets": {"gadget": frozenset({Line(0, 1), Line(0, 2)})}}


def test_two_fields_holding_one_kind_may_accept_different_lines_of_it() -> None:
    accepts = {"left": {"gadget": ("0.1",)}, "right": {"gadget": ("0.2",)}}
    definition = compiled(Pair, Version[Pair, Pair](line="0.1", spec=Pair, accepts=accepts))
    assert definition.accepts == {
        "left": {"gadget": frozenset({Line(0, 1)})},
        "right": {"gadget": frozenset({Line(0, 2)})},
    }


def test_a_field_in_a_nested_value_is_named_by_its_path_and_must_be_accepted_too() -> None:
    with pytest.raises(DefinitionError, match=r"inner\.gadgets"):
        compiled(Drawer, Version[Drawer, Drawer](line="0.1", spec=Drawer))
    accepts = {"inner.gadgets": {"gadget": ("0.1",)}}
    compiled(Drawer, Version[Drawer, Drawer](line="0.1", spec=Drawer, accepts=accepts))


def empty_shelf(spec: Gadget) -> Shelf:
    return Shelf()


def test_what_a_line_accepts_is_read_from_its_own_spec_not_the_kinds_model() -> None:
    # The kind's model holds gadgets, but this line's spec holds nothing, so it accepts nothing.
    version = Version[Gadget, Shelf](line="0.1", spec=Gadget, to_model=empty_shelf)
    assert compiled(Shelf, version).accepts == {}


@pytest.mark.parametrize(
    ("model", "version", "problem"),
    [
        (Gadget, Version(line="1", spec=GadgetSpec0_1, to_model=from_0_1), r"MAJOR\.MINOR"),
        (
            Gadget,
            Version[GadgetSpec0_1, Gadget](line="0.1", spec=GadgetSpec0_1),
            "needs a to_model",
        ),
        (Gadget, Version(line="0.1", spec=Lax, to_model=from_lax), "Lax loosens Spec's config"),
        (
            Shelf,
            Version[Shelf, Shelf](line="0.1", spec=Shelf),
            r"accepts for \[\], but its spec's fields holding objects are \['gadgets'\]",
        ),
        (Shelf, shelf_line(gadget=()), "gadgets accepts no lines of gadget"),
        (Shelf, shelf_line(gadget=("1",)), r"MAJOR\.MINOR"),
        (
            Shelf,
            shelf_line(gadget=("0.1",), widget=("0.1",)),
            r"gadgets accepts \['gadget', 'widget'\], but holds \['gadget'\]",
        ),
        (
            Cabinet,
            Version[Cabinet, Cabinet](line="0.1", spec=Cabinet),
            "keeps objects in a mapping",
        ),
        (Empty, Version[Empty, Empty](line="0.1", spec=Empty), "Empty.gadgets holds no kinds"),
        (
            Shelf,
            Version[Shelf, Shelf](
                line="0.1", spec=Shelf, accepts={"gadgets": {"gadget": ("0.1",)}, "bins": {}}
            ),
            r"accepts for \['bins', 'gadgets'\]",
        ),
    ],
)
def test_a_line_declared_wrongly_is_refused(
    model: type[Spec], version: Version[Any, Any], problem: str
) -> None:
    with pytest.raises(DefinitionError, match=problem):
        compiled(model, version)


def test_a_node_needs_a_role_with_a_handle() -> None:
    version = Version[Gadget, Gadget](line="0.1", spec=Gadget)
    with pytest.raises(DefinitionError, match="a node is named by its handle"):
        compiled(Gadget, version, node=True, role=Role.ENTRY)


class Value(Spec):
    name: str = ""


def value_kind(name: str, role: Role = Role.VALUE, **version: Any) -> Kind[Value]:
    line = Version[Value, Value](line="0.1", spec=Value, **version)
    return Kind(name=name, role=role, model=Value, versions=(line,))


def test_an_implementation_is_named_for_its_contract_and_says_which_line_it_implements() -> None:
    kind = value_kind("source/list", contract="0.2")
    assert kind.implements == "source"
    assert compile_kind(kind, kind.versions[0]).contract == Implements("source", Line(0, 2))
    assert value_kind("value").implements is None


@pytest.mark.parametrize(
    ("kind", "problem"),
    [
        (value_kind("source/list"), "says which line of source it implements"),
        (value_kind("source/list", contract="x"), r"MAJOR\.MINOR"),
        (value_kind("value", contract="0.1"), "names a contract line, but implements no contract"),
        (value_kind("source/sub", Role.CONTRACT, contract="0.1"), "a contract's name has no /"),
    ],
)
def test_an_implementation_declared_wrongly_is_refused(kind: Kind[Any], problem: str) -> None:
    with pytest.raises(DefinitionError, match=problem):
        compile_kind(kind, kind.versions[0])


def test_a_contracts_lines_need_no_converter_as_a_contract_is_never_written() -> None:
    kind = Kind(
        name="source",
        role=Role.CONTRACT,
        model=Value,
        versions=(Version[GadgetSpec0_1, Value](line="0.1", spec=GadgetSpec0_1),),
    )
    assert compile_kind(kind, kind.versions[0]).line == Line(0, 1)


def _nowhere(ref: Any, within: Any) -> Any:
    return within


@pytest.mark.parametrize(
    ("kind", "problem"),
    [
        (
            Kind(
                name="ref/thing",
                role=Role.REF,
                model=Value,
                versions=(Version[Value, Value](line="0.1", spec=Value, contract="0.1"),),
            ),
            "a ref says where it points, with a locate part",
        ),
        (
            Kind(
                name="value",
                role=Role.VALUE,
                model=Value,
                versions=(Version[Value, Value](line="0.1", spec=Value),),
                locate=_nowhere,
            ),
            "only a ref locates",
        ),
    ],
)
def test_only_a_refs_implementation_has_a_locate_part(kind: Kind[Any], problem: str) -> None:
    with pytest.raises(DefinitionError, match=problem):
        compile_kind(kind, kind.versions[0])
