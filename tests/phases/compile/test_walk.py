"""Walking a file's object and every object written inside it, a pass-through's child in its
place."""

from collections.abc import Sequence
from copy import deepcopy
from functools import partial
from typing import Annotated, Any

import pytest
from tests.support.walk import written

from treepos.core.codes import Code
from treepos.core.findings import Finding
from treepos.core.paths import FieldPath, NodePath
from treepos.framework.bounded import Bounded, Written
from treepos.framework.built import Built
from treepos.framework.catalogue import Catalogue
from treepos.framework.holds import Held, Holds
from treepos.framework.kind import Kind, Role
from treepos.framework.many import Many
from treepos.framework.pass_through import Wrapping
from treepos.framework.problem import Problem
from treepos.framework.spec import Spec
from treepos.phases.compile.walk import build, object_node

FILE = NodePath(("acme",))


class Garden(Spec):
    widgets: Annotated[Many[Held], Holds("widget")] = ()


class Realm(Spec):
    realms: Annotated[Many[Held], Holds("realm")] = ()
    widgets: Annotated[Many[Held], Holds("widget")] = ()
    garden: Garden | None = None
    gardens: Many[Garden] = ()
    best: Annotated[Held | None, Holds("widget")] = None


class Widget(Spec):
    size: int = 1


class Wrap(Spec):
    """A pass-through, as a policy is, that refuses what's below it with the handle it's told to,
    and fills a widget's size where its file writes none."""

    note: str = ""
    refuses: str | None = None
    fills: int | None = None
    child: Held


def refusing(chain: Sequence[Wrapping], written: Written) -> Bounded:
    placed = written.placed
    refused = [w for w in chain if w.wrapper.placed.spec.refuses == placed.handle]
    problems = tuple(
        Problem(Code.POLICY_VIOLATION, {"problem": f"no {placed.handle} here"}) for _ in refused
    )
    sizes = [w.wrapper.placed.spec.fills for w in chain if w.wrapper.placed.spec.fills is not None]
    if placed.definition.name == "widget" and sizes and "size" not in written.spec:
        filled = written.revalidate(written.spec | {"size": sizes[-1]}).value
        assert filled is not None
        return Bounded(filled, problems)
    return Bounded(placed, problems)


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
            bounds=refusing,
        ),
    ]
)


widget, realm, wrap = (partial(written, kind) for kind in ("widget", "realm", "wrap"))


def walked(document: object) -> tuple[Built | None, list[Finding]]:
    outcome = build(document, catalogue=CATALOGUE, within=NodePath(), file_node=FILE)
    assert all(f.node == FILE for f in outcome.findings)
    return outcome.value, list(outcome.findings)


def found(findings: list[Finding]) -> list[tuple[Code, str]]:
    return [(f.code, str(f.at)) for f in findings]


def test_each_held_object_is_built_under_the_field_that_holds_it() -> None:
    top, findings = walked(
        realm("acme", realms=[realm("sub", widgets=[widget("w")])], widgets=[widget("v", size=3)])
    )
    assert findings == []
    assert top is not None
    [sub, v] = top.children
    assert (sub.at, v.at) == (FieldPath(("realms", 0)), FieldPath(("widgets", 0)))
    assert v.built.placed.spec == Widget(size=3)
    [w] = sub.built.children
    assert w.built.placed.handle == "w"


def test_a_node_kind_makes_a_node_and_the_rest_are_its_content() -> None:
    top, _ = walked(realm("acme", realms=[realm("sub", widgets=[widget("w")])]))
    assert top is not None
    sub = top.children[0].built
    assert (top.node, sub.node, sub.children[0].built.node) == (
        FILE,
        FILE.child("sub"),
        FILE.child("sub"),
    )


def test_objects_are_found_inside_nested_values_too() -> None:
    top, findings = walked(
        realm(
            "acme",
            garden={"widgets": [widget("a")]},
            gardens=[{"widgets": []}, {"widgets": [widget("b")]}],
            best=widget("c"),
        )
    )
    assert findings == []
    assert top is not None
    assert [(str(c.at), c.built.placed.handle) for c in top.children] == [
        ("garden.widgets[0]", "a"),
        ("gardens[1].widgets[0]", "b"),
        ("best", "c"),
    ]


def test_a_findings_path_runs_from_the_files_object_down() -> None:
    _, findings = walked(realm("acme", realms=[realm("sub", widgets=[widget("w", size="big")])]))
    assert found(findings) == [(Code.SCHEMA_INVALID, "spec.realms[0].spec.widgets[0].spec.size")]


def test_a_broken_held_object_is_left_out_and_its_siblings_still_built() -> None:
    top, findings = walked(realm("acme", widgets=[widget("bad", size="big"), widget("good")]))
    assert found(findings) == [(Code.SCHEMA_INVALID, "spec.widgets[0].spec.size")]
    assert top is not None
    assert [c.built.placed.handle for c in top.children] == ["good"]


def test_a_field_holds_only_its_kinds() -> None:
    top, findings = walked(realm("acme", widgets=[realm("intruder", colour="red")]))
    assert found(findings) == [(Code.SCHEMA_INVALID, "spec.widgets[0]")]
    assert findings[0].summary == "this field holds widget, not realm"
    assert top is not None
    assert top.children == ()


def test_a_held_value_that_isnt_a_mapping_is_the_holders_error() -> None:
    top, findings = walked(realm("acme", widgets=["w"]))
    assert found(findings) == [(Code.SCHEMA_INVALID, "spec.widgets[0]")]
    assert top is None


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
    assert found(findings) == [(Code.SCHEMA_INVALID, "spec.widgets[0].spec.child")]
    assert top is not None
    assert top.children == ()


def test_every_pass_through_above_an_object_bounds_it_as_its_read_and_its_still_built() -> None:
    wrapped = wrap("outer", refuses="w", child=wrap("inner", child=widget("w")))
    top, findings = walked(realm("acme", widgets=[wrapped]))
    assert found(findings) == [(Code.POLICY_VIOLATION, "spec.widgets[0].spec.child.spec.child")]
    assert top is not None
    assert [c.built.placed.handle for c in top.children] == ["w"]


def test_a_pass_through_is_an_object_below_those_outside_it() -> None:
    wrapped = wrap("outer", refuses="inner", child=wrap("inner", child=widget("w")))
    _, findings = walked(realm("acme", widgets=[wrapped]))
    assert found(findings) == [(Code.POLICY_VIOLATION, "spec.widgets[0].spec.child")]


def test_a_broken_wrapper_or_child_is_left_out_with_its_findings() -> None:
    _, findings = walked(realm("acme", widgets=[wrap("p", note=3, child=widget("w"))]))
    assert found(findings) == [(Code.SCHEMA_INVALID, "spec.widgets[0].spec.note")]
    _, findings = walked(realm("acme", widgets=[wrap("p", child=widget("w", size="big"))]))
    assert found(findings) == [(Code.SCHEMA_INVALID, "spec.widgets[0].spec.child.spec.size")]


class Source(Spec):
    pass


class ListSource(Source):
    members: Many[str] = ()


class GroupSource(Source):
    group: str


@pytest.mark.parametrize(
    ("document", "node"),
    [
        (realm("acme"), FILE),
        (wrap("around", child=wrap("inner", child=realm("acme"))), FILE),
        (realm("acme", colour="red"), FILE),  # its own findings are its node's
        (widget("w"), NodePath()),  # no node
        ({"kind": "realm", "spec": {}}, NodePath()),  # no handle
        ("not a mapping", NodePath()),
    ],
    ids=["a node", "wrapped", "not valid", "no node", "no handle", "no object"],
)
def test_a_files_object_is_the_node_its_handle_names_read_before_its_walked(
    document: object, node: NodePath
) -> None:
    assert object_node(document, CATALOGUE, NodePath()) == node


class Badge(Spec):
    pass


class Club(Spec):
    source: Annotated[Held, Holds("source")]


def implementation(name: str, spec: type[Source]) -> Kind[Any]:
    return Kind(name=name, role=Role.VALUE, spec=spec)


INTERFACES = Catalogue.build(
    [
        Kind(
            name="club",
            role=Role.OBJECT,
            spec=Club,
        ),
        Kind(
            name="source",
            role=Role.CONTRACT,
            spec=Source,
        ),
        implementation("source/list", ListSource),
        implementation("source/group", GroupSource),
        Kind(name="badge", role=Role.CONTRACT, spec=Badge),
        Kind(name="badge/gold", role=Role.VALUE, spec=Badge),
    ]
)


def club(source: dict[str, Any]) -> dict[str, Any]:
    return written("club", "chess", source=source)


LISTED = written("source/list", members=["alice"])


def built_club(source: dict[str, Any]) -> tuple[Built | None, list[str]]:
    outcome = build(club(source), catalogue=INTERFACES, within=NodePath(), file_node=FILE)
    return outcome.value, [f.summary for f in outcome.findings]


def test_a_holder_takes_every_implementation_of_a_contract_it_holds() -> None:
    group = written("source/group", group="eng")
    for source, model in (
        (LISTED, ListSource(members=("alice",))),
        (group, GroupSource(group="eng")),  # another implementation, which no holder names
    ):
        top, findings = built_club(source)
        assert findings == []
        assert top is not None
        assert top.children[0].built.placed.spec == model


def test_an_implementation_of_a_contract_the_field_doesnt_hold_is_refused() -> None:
    _, findings = built_club(written("badge/gold"))
    assert findings == ["this field holds source, not badge/gold"]


def test_a_contract_is_never_written_as_an_object() -> None:
    _, findings = built_club(written("source"))
    assert findings == ["source is an interface: write one of source/group, source/list"]


def test_a_pass_through_fills_what_an_objects_file_leaves_unwritten_and_changes_no_file() -> None:
    document = realm(
        "acme",
        widgets=[
            wrap("w", child=widget("w"), fills=9),
            wrap("v", child=widget("v", size=3), fills=9),
        ],
    )
    before = deepcopy(document)
    top, findings = walked(document)
    assert top is not None
    assert findings == []
    assert [c.built.placed.spec.size for c in top.children] == [9, 3]
    assert document == before
