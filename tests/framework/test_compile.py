"""Compiling one line of a kind, which refuses a line declared wrongly."""

from typing import Annotated, Any

import pytest
from pydantic import ConfigDict

from treepos.core.versions import Line
from treepos.framework.compile import compile_kind
from treepos.framework.errors import DefinitionError
from treepos.framework.holds import Held, Holds
from treepos.framework.kind import Kind, Role, Version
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


def shelf_line(**accepts: tuple[str, ...]) -> Version[Shelf, Shelf]:
    return Version[Shelf, Shelf](line="0.1", spec=Shelf, accepts=accepts)


def compiled(
    model: type[Spec],
    version: Version[Any, Any],
    *,
    node: bool = False,
    role: Role = Role.OBJECT,
) -> Any:
    kind = Kind(name="thing", role=role, model=model, node=node, versions=(version,))
    return compile_kind(kind, version)


def test_a_line_keeps_its_spec_converter_and_what_it_accepts() -> None:
    version = Version[Shelf, Shelf](line="0.1", spec=Shelf, accepts={"gadget": ("0.1", "0.2")})
    definition = compiled(Shelf, version)
    assert (definition.name, definition.line) == ("thing", Line(0, 1))
    assert definition.accepts == {"gadget": frozenset({Line(0, 1), Line(0, 2)})}


def test_a_kind_held_in_a_nested_value_must_be_accepted_too() -> None:
    with pytest.raises(DefinitionError, match=r"its model holds \['gadget'\]"):
        compiled(Drawer, Version[Drawer, Drawer](line="0.1", spec=Drawer))
    compiled(Drawer, Version[Drawer, Drawer](line="0.1", spec=Drawer, accepts={"gadget": ("0.1",)}))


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
            r"accepts \[\], but its model holds",
        ),
        (
            Shelf,
            Version[Shelf, Shelf](line="0.1", spec=Shelf, accepts={"gadget": ()}),
            "accepts no lines of gadget",
        ),
        (
            Shelf,
            Version[Shelf, Shelf](line="0.1", spec=Shelf, accepts={"gadget": ("1",)}),
            r"MAJOR\.MINOR",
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
                line="0.1", spec=Shelf, accepts={"gadget": ("0.1",), "widget": ("0.1",)}
            ),
            r"accepts \['gadget', 'widget'\], but its model holds \['gadget'\]",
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
