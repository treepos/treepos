"""What a desired part may read: the objects of a kind anywhere in the tree; and which wanted object
declares each."""

from typing import Annotated, Any

from tests.support.toy_type import toy_type
from tests.support.walk import built, written

from treepos.core.paths import NodePath
from treepos.framework.catalogue import Catalogue
from treepos.framework.holds import Held, Holds
from treepos.framework.kind import Kind, Role
from treepos.framework.many import Many
from treepos.framework.object_type import ObjectType
from treepos.framework.spec import Spec
from treepos.framework.tree import TreeContext, Wanted, declarers


class Realm(Spec):
    widgets: Annotated[Many[Held], Holds("widget")] = ()


class Widget(Spec):
    pass


class Wrap(Spec):
    child: Held


CATALOGUE = Catalogue.build(
    [
        Kind(name="realm", role=Role.OBJECT, spec=Realm, node=True),
        Kind(name="widget", role=Role.OBJECT, spec=Widget),
        Kind(name="wrap", role=Role.PASS_THROUGH, spec=Wrap),
    ]
)


def handles(document: object, kind: str) -> list[str | None]:
    """The handle of each object of `kind` in the tree `document` builds, in the order found."""
    top, findings = built(document, CATALOGUE)
    assert (findings, top is not None) == ([], True)
    assert top is not None
    return [each.placed.handle for each in TreeContext(tree=top).of_kind(kind)]


def test_of_kind_finds_every_object_of_a_kind_in_tree_order_the_root_included() -> None:
    root = written("realm", "acme", widgets=[written("widget", h) for h in ("a", "b")])
    assert handles(root, "widget") == ["a", "b"]
    assert handles(root, "realm") == ["acme"]


def test_of_kind_finds_a_pass_through_before_the_object_it_stands_around() -> None:
    inner = written("wrap", "inner", child=written("widget", "a"))
    root = written("realm", "acme", widgets=[written("wrap", "outer", child=inner)])
    assert handles(root, "wrap") == ["outer", "inner"]
    assert handles(root, "widget") == ["a"]


def test_each_wanted_object_is_declared_by_the_one_that_opens_its_node_if_one_does() -> None:
    widgets: ObjectType[str, Any] = toy_type("widget", address=str, diff=lambda desired, live: ())
    org = NodePath(("acme",))
    data = org.child("data")
    ml = data.child("ml")
    wanted = [
        Wanted(widgets, "data", org, declares=data),
        Wanted(widgets, "web", org),
        Wanted(widgets, "ml", data, declares=ml),
        Wanted(widgets, "model", ml),
        Wanted(widgets, "etl", data),
    ]
    assert declarers(wanted) == [None, None, 0, 2, 0]
