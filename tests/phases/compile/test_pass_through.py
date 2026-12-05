"""A pass-through, such as a policy, in the walk: checked as itself, its child held in its place."""

from functools import partial
from typing import Annotated

from tests.support.walk import written

from treepos.core.codes import Code
from treepos.core.paths import FieldPath, NodePath
from treepos.framework.built import Built
from treepos.framework.catalogue import Catalogue
from treepos.framework.holds import Held, Holds
from treepos.framework.kind import Kind, Role
from treepos.framework.many import Many
from treepos.framework.spec import Spec
from treepos.phases.compile.walk import build


class Realm(Spec):
    realms: Annotated[Many[Held], Holds("realm")] = ()
    widgets: Annotated[Many[Held], Holds("widget")] = ()


class Widget(Spec):
    size: int = 1


class Wrap(Spec):
    note: str = ""
    child: Held


CATALOGUE = Catalogue.build(
    [
        Kind(
            name="realm",
            role=Role.OBJECT,
            spec=Realm,
            node=True,
        ),
        Kind(
            name="widget",
            role=Role.OBJECT,
            spec=Widget,
        ),
        Kind(
            name="wrap",
            role=Role.PASS_THROUGH,
            spec=Wrap,
        ),
    ]
)
FILE = NodePath(("acme",))
realm, widget, wrap = (partial(written, kind) for kind in ("realm", "widget", "wrap"))


def walked(document: object) -> tuple[Built | None, list[tuple[Code, str]]]:
    outcome = build(document, catalogue=CATALOGUE, within=NodePath(), file_node=FILE)
    return outcome.value, [(f.code, str(f.at)) for f in outcome.findings]


def test_a_childs_place_is_kept_and_what_wraps_it_comes_with_it_outermost_first() -> None:
    inner = wrap("inner", note="b", child=widget("w", size=3))
    top, findings = walked(realm("acme", widgets=[wrap("outer", note="a", child=inner)]))
    assert findings == []
    assert top is not None
    [held] = top.children
    assert (held.at, held.built.placed.handle, held.built.placed.spec) == (
        FieldPath(("widgets", 0)),
        "w",
        Widget(size=3),
    )
    assert [(w.placed.handle, w.placed.spec.note) for w in held.built.wrapped_by] == [
        ("outer", "a"),
        ("inner", "b"),
    ]
    assert all(w.node == FILE for w in held.built.wrapped_by)


def test_a_wrapped_node_is_a_node_of_its_own_and_its_wrapper_is_in_the_node_holding_it() -> None:
    top, _ = walked(realm("acme", realms=[wrap("p", child=realm("sub"))]))
    assert top is not None
    sub = top.children[0].built
    assert (sub.node, sub.wrapped_by[0].node) == (FILE.child("sub"), FILE)


def test_a_child_is_held_as_the_position_takes_it_as_if_written_there() -> None:
    top, findings = walked(realm("acme", widgets=[wrap("p", child=realm("r"))]))
    assert findings == [(Code.SCHEMA_INVALID, "spec.widgets[0].spec.child")]
    assert top is not None
    assert top.children == ()


def test_a_broken_wrapper_or_child_is_left_out_with_its_findings() -> None:
    _, findings = walked(realm("acme", widgets=[wrap("p", note=3, child=widget("w"))]))
    assert findings == [(Code.SCHEMA_INVALID, "spec.widgets[0].spec.note")]
    _, findings = walked(realm("acme", widgets=[wrap("p", child=widget("w", size="big"))]))
    assert findings == [(Code.SCHEMA_INVALID, "spec.widgets[0].spec.child.spec.size")]
