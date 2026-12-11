"""Compiling one kind, which refuses one declared wrongly."""

from typing import Annotated, Any

import pytest
from pydantic import ConfigDict

from treepos.framework.compile import compile_kind
from treepos.framework.errors import DefinitionError
from treepos.framework.holds import Held, Holds
from treepos.framework.kind import Kind, Role
from treepos.framework.many import Many
from treepos.framework.spec import Spec


class Gadget(Spec):
    name: str


class Lax(Spec):
    model_config = ConfigDict(extra="allow")
    name: str


class Cabinet(Spec):
    by_name: dict[str, Held]


class Empty(Spec):
    gadgets: Annotated[Many[Held], Holds()] = ()


class Value(Spec):
    name: str = ""


def kind(
    spec: type[Spec] = Gadget, name: str = "thing", role: Role = Role.OBJECT, **more: Any
) -> Kind[Any]:
    return Kind(name=name, role=role, spec=spec, **more)


def test_a_kind_compiles_to_its_spec_and_an_envelope_for_it() -> None:
    definition = compile_kind(kind())
    assert (definition.name, definition.spec) == ("thing", Gadget)
    envelope = definition.envelope.model_validate(
        {"kind": "thing", "handle": "a", "spec": {"name": "x"}}
    )
    assert envelope.spec == Gadget(name="x")


@pytest.mark.parametrize(
    ("declared", "problem"),
    [
        (kind(Lax), "Lax loosens Spec's config"),
        (kind(Cabinet), "keeps objects in a mapping"),
        (kind(Empty), "Empty.gadgets holds no kinds"),
        (kind(role=Role.ENTRY, node=True), "a node is named by its handle"),
        (kind(Value, "source/sub", Role.CONTRACT), "a contract's name has no /"),
    ],
)
def test_a_kind_declared_wrongly_is_refused(declared: Kind[Any], problem: str) -> None:
    with pytest.raises(DefinitionError, match=problem):
        compile_kind(declared)


def test_an_implementation_is_named_for_its_contract() -> None:
    assert kind(Value, "source/list", Role.VALUE).implements == "source"
    assert kind(Value, "value", Role.VALUE).implements is None


def _nowhere(ref: Any, within: Any, org: Any) -> Any:
    return within


@pytest.mark.parametrize(
    ("declared", "problem"),
    [
        (kind(Value, "ref/thing", Role.REF), "a ref says where it points, with a locate part"),
        (kind(Value, "value", Role.VALUE, locate=_nowhere), "only a ref locates"),
    ],
)
def test_only_a_refs_implementation_has_a_locate_part(declared: Kind[Any], problem: str) -> None:
    with pytest.raises(DefinitionError, match=problem):
        compile_kind(declared)
