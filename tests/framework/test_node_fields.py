"""A field holds nodes or contents, never both, so a ref's file is always one node's input."""

from typing import Annotated, Any

import pytest
from tests.support.accepts import accepting

from treepos.framework.catalogue import Catalogue
from treepos.framework.errors import DefinitionError
from treepos.framework.holds import Held, Holds
from treepos.framework.kind import Kind, Role, Version
from treepos.framework.many import Many
from treepos.framework.spec import Spec


class Thing(Spec):
    name: str = ""


class Mixed(Spec):
    items: Annotated[Many[Held], Holds("realm", "thing")] = ()


class Apart(Spec):
    realms: Annotated[Many[Held], Holds("realm")] = ()
    things: Annotated[Many[Held], Holds("thing")] = ()


def kind(
    name: str, model: type[Spec], *, node: bool = False, **accepts: tuple[str, ...]
) -> Kind[Any]:
    version = Version[Any, Any](line="0.1", spec=model, accepts=accepting(model, **accepts))
    return Kind(name=name, role=Role.OBJECT, model=model, node=node, versions=(version,))


REALM = kind("realm", Thing, node=True)
THING = kind("thing", Thing)


def test_a_field_holding_both_nodes_and_contents_is_refused() -> None:
    holder = kind("holder", Mixed, realm=("0.1",), thing=("0.1",))
    with pytest.raises(DefinitionError, match="holds both nodes and contents"):
        Catalogue.build([holder, REALM, THING])


def test_fields_each_holding_one_or_the_other_build() -> None:
    holder = kind("holder", Apart, realm=("0.1",), thing=("0.1",))
    Catalogue.build([holder, REALM, THING])
