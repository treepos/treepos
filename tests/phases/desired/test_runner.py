"""The desired phase: what every object in the built tree wants of GitHub, in tree order."""

from collections.abc import Iterator
from dataclasses import dataclass
from typing import Annotated, Any

from tests.support.accepts import accepting

from treepos.core.paths import NodePath
from treepos.framework.built import Built
from treepos.framework.catalogue import Catalogue
from treepos.framework.described import Described
from treepos.framework.holds import Held, Holds
from treepos.framework.kind import Kind, Role, Version
from treepos.framework.many import Many
from treepos.framework.object_type import ObjectType
from treepos.framework.spec import Spec
from treepos.framework.tree import TreeContext, Wanted
from treepos.phases.compile.walk import build
from treepos.phases.desired.runner import desired


@dataclass(frozen=True)
class Light:
    name: str


def unchanged(desired: Light, live: Light | None) -> tuple[str, ...]:
    return ()  # never called: the runner only collects what's wanted


LIGHTS = ObjectType[Light, str](
    name="light",
    address=lambda light: light.name,
    diff=unchanged,
    remove=lambda lights: (),
    describe=lambda op, org: Described("toy", {}, {}, {}),
    read_back=lambda described, org: "on",
    unmet=lambda op, live: None,
)


class Realm(Spec):
    realms: Annotated[Many[Held], Holds("realm")] = ()
    lamps: Annotated[Many[Held], Holds("lamp")] = ()


class Lamp(Spec):
    name: str


def lamp_light(lamp: Built, ctx: TreeContext) -> Iterator[Wanted[Any]]:
    yield Wanted(LIGHTS, Light(lamp.placed.spec.name), lamp.node)


CATALOGUE = Catalogue.build(
    [
        Kind(
            name="realm",
            role=Role.OBJECT,
            model=Realm,
            node=True,
            versions=(
                Version(
                    line="0.1", spec=Realm, accepts=accepting(Realm, realm=("0.1",), lamp=("0.1",))
                ),
            ),
        ),
        Kind(
            name="lamp",
            role=Role.OBJECT,
            model=Lamp,
            versions=(Version(line="0.1", spec=Lamp),),
            desired=lamp_light,
        ),
    ]
)


def thing(kind: str, handle: str, **spec: Any) -> dict[str, Any]:
    return {"kind": kind, "version": "0.1.0", "handle": handle, "spec": spec}


def test_each_object_says_what_it_wants_before_what_it_holds_in_its_fields_order() -> None:
    # Realm's fields hold realms before lamps, so sub's lamp, b, comes before acme's lamp, a.
    tree = build(
        thing(
            "realm",
            "acme",
            lamps=[thing("lamp", "a", name="a")],
            realms=[thing("realm", "sub", lamps=[thing("lamp", "b", name="b")])],
        ),
        catalogue=CATALOGUE,
        within=NodePath(),
        file_node=NodePath(("acme",)),
    ).value
    assert tree is not None
    assert desired(tree) == (
        Wanted(LIGHTS, Light("b"), NodePath(("acme", "sub"))),
        Wanted(LIGHTS, Light("a"), NodePath(("acme",))),
    )
