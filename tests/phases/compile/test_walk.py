"""Walking a file's object and every object written inside it."""

from typing import Annotated, Any

from treepos.core.codes import Code
from treepos.core.findings import Finding
from treepos.core.paths import FieldPath, NodePath
from treepos.framework.built import Built
from treepos.framework.catalogue import Catalogue
from treepos.framework.holds import Held, Holds
from treepos.framework.kind import Kind, Role
from treepos.framework.many import Many
from treepos.framework.spec import Spec
from treepos.phases.compile.walk import build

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
    ]
)


def widget(handle: str, **spec: Any) -> dict[str, Any]:
    return {"kind": "widget", "handle": handle, "spec": spec}


def realm(handle: str, **spec: Any) -> dict[str, Any]:
    return {"kind": "realm", "handle": handle, "spec": spec}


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


def test_a_held_object_carrying_a_version_is_refused_saying_kinds_have_none() -> None:
    _, findings = walked(realm("acme", widgets=[widget("w") | {"version": "0.1.0"}]))
    assert [(str(f.at), f.summary) for f in findings] == [
        ("spec.widgets[0].version", "kinds have no version: remove it")
    ]


def test_a_held_value_that_isnt_a_mapping_is_the_holders_error() -> None:
    top, findings = walked(realm("acme", widgets=["w"]))
    assert found(findings) == [(Code.SCHEMA_INVALID, "spec.widgets[0]")]
    assert top is None


class Source(Spec):
    pass


class ListSource(Source):
    members: Many[str] = ()


class GroupSource(Source):
    group: str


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
    return {"kind": "club", "handle": "chess", "spec": {"source": source}}


LISTED = {"kind": "source/list", "spec": {"members": ["alice"]}}


def built_club(source: dict[str, Any]) -> tuple[Built | None, list[str]]:
    outcome = build(club(source), catalogue=INTERFACES, within=NodePath(), file_node=FILE)
    return outcome.value, [f.summary for f in outcome.findings]


def test_a_holder_takes_every_implementation_of_a_contract_it_holds() -> None:
    group = {"kind": "source/group", "spec": {"group": "eng"}}
    for source, model in (
        (LISTED, ListSource(members=("alice",))),
        (group, GroupSource(group="eng")),  # another implementation, which no holder names
    ):
        top, findings = built_club(source)
        assert findings == []
        assert top is not None
        assert top.children[0].built.placed.spec == model


def test_an_implementation_of_a_contract_the_field_doesnt_hold_is_refused() -> None:
    _, findings = built_club({"kind": "badge/gold", "spec": {}})
    assert findings == ["this field holds source, not badge/gold"]


def test_a_contract_is_never_written_as_an_object() -> None:
    _, findings = built_club({"kind": "source", "spec": {}})
    assert findings == ["source is an interface: write one of source/group, source/list"]
