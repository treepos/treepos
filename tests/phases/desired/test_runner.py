"""The desired phase: what every object in the built tree wants of GitHub, in tree order."""

from collections.abc import Iterator
from dataclasses import dataclass
from functools import partial
from typing import Annotated, Any

from tests.support.toy_type import toy_type
from tests.support.walk import written

from treepos.core.paths import NodePath
from treepos.framework.built import Built
from treepos.framework.catalogue import Catalogue
from treepos.framework.holds import Held, Holds
from treepos.framework.kind import Kind, Role
from treepos.framework.many import Many
from treepos.framework.object_type import ObjectType
from treepos.framework.run import Run
from treepos.framework.spec import Spec
from treepos.framework.tree import DesiredContext, Wanted
from treepos.phases.compile.walk import build
from treepos.phases.desired.runner import desired


@dataclass(frozen=True)
class Light:
    name: str


def unchanged(desired: Light, live: Light | None) -> tuple[str, ...]:
    return ()  # never called: the runner only collects what's wanted


LIGHTS: ObjectType[Light, Any] = toy_type("light", lambda light: light.name, unchanged)


class Realm(Spec):
    realms: Annotated[Many[Held], Holds("realm")] = ()
    lamps: Annotated[Many[Held], Holds("lamp")] = ()


class Lamp(Spec):
    name: str


class Shade(Spec):
    child: Held


def lamp_light(lamp: Built, ctx: DesiredContext) -> Iterator[Wanted[Any]]:
    yield Wanted(LIGHTS, Light(lamp.placed.spec.name), lamp.node)


CATALOGUE = Catalogue.build(
    [
        Kind(
            name="realm",
            role=Role.OBJECT,
            spec=Realm,
            node=True,
        ),
        Kind(
            name="lamp",
            role=Role.OBJECT,
            spec=Lamp,
            desired=lamp_light,
        ),
        Kind(name="shade", role=Role.PASS_THROUGH, spec=Shade),
    ]
)
realm, lamp, shade = (partial(written, kind) for kind in ("realm", "lamp", "shade"))


def wanted(document: dict[str, Any]) -> tuple[Wanted[Any], ...]:
    tree = build(
        document, catalogue=CATALOGUE, within=NodePath(), file_node=NodePath(("acme",))
    ).value
    assert tree is not None
    return desired(tree, Run("1", NodePath(("acme",))))


def test_each_object_says_what_it_wants_before_what_it_holds_in_its_fields_order() -> None:
    # Realm's fields hold realms before lamps, so sub's lamp, b, comes before acme's lamp, a.
    assert wanted(
        realm(
            "acme",
            lamps=[lamp("a", name="a")],
            realms=[realm("sub", lamps=[lamp("b", name="b")])],
        )
    ) == (
        Wanted(LIGHTS, Light("b"), NodePath(("acme", "sub"))),
        Wanted(LIGHTS, Light("a"), NodePath(("acme",))),
    )


def test_an_object_a_pass_through_stands_around_is_still_wanted() -> None:
    assert wanted(realm("acme", lamps=[shade("s", child=lamp("a", name="a"))])) == (
        Wanted(LIGHTS, Light("a"), NodePath(("acme",))),
    )
