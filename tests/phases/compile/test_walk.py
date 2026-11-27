"""Walking a file's object and every object written inside it."""

from typing import Annotated, Any

import pytest
from tests.support.accepts import accepting

from treepos.core.codes import Code
from treepos.core.findings import Finding
from treepos.core.paths import FieldPath, NodePath
from treepos.framework.built import Built
from treepos.framework.catalogue import Catalogue
from treepos.framework.holds import Held, Holds
from treepos.framework.kind import Kind, Role, Version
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
            model=Realm,
            node=True,
            versions=(
                Version(
                    line="0.1",
                    spec=Realm,
                    accepts=accepting(Realm, realm=("0.1",), widget=("0.1",)),
                ),
            ),
        ),
        Kind(
            name="widget",
            role=Role.OBJECT,
            model=Widget,
            versions=(Version(line="0.1", spec=Widget), Version(line="0.2", spec=Widget)),
        ),
    ]
)


def widget(handle: str, version: str = "0.1.0", **spec: Any) -> dict[str, Any]:
    return {"kind": "widget", "version": version, "handle": handle, "spec": spec}


def realm(handle: str, **spec: Any) -> dict[str, Any]:
    return {"kind": "realm", "version": "0.1.0", "handle": handle, "spec": spec}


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


def test_a_held_object_must_be_at_a_version_its_holder_accepts() -> None:
    _, findings = walked(realm("acme", widgets=[widget("w", version="0.2.0", size="big")]))
    assert found(findings) == [(Code.VERSION_NOT_ACCEPTED, "spec.widgets[0]")]
    assert findings[0].summary == "realm 0.1 accepts widget 0.1 here, not 0.2"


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


class Club(Spec):
    source: Annotated[Held, Holds("source")]


def implementation(name: str, model: type[Source], *lines: tuple[str, str]) -> Kind[Any]:
    versions = tuple(
        Version[Any, Any](line=line, spec=model, contract=contract) for line, contract in lines
    )
    return Kind(name=name, role=Role.VALUE, model=model, versions=versions)


INTERFACES = Catalogue.build(
    [
        Kind(
            name="club",
            role=Role.OBJECT,
            model=Club,
            versions=(Version(line="0.1", spec=Club, accepts={"source": {"source": ("0.1",)}}),),
        ),
        Kind(
            name="source",
            role=Role.CONTRACT,
            model=Source,
            versions=(Version(line="0.1", spec=Source), Version(line="0.2", spec=Source)),
        ),
        implementation("source/list", ListSource, ("0.1", "0.1"), ("0.2", "0.1"), ("0.3", "0.2")),
        implementation("source/group", GroupSource, ("0.1", "0.1")),
    ]
)


def club(source: dict[str, Any]) -> dict[str, Any]:
    return {"kind": "club", "version": "0.1.0", "handle": "chess", "spec": {"source": source}}


def listed(version: str) -> dict[str, Any]:
    return {"kind": "source/list", "version": version, "spec": {"members": ["alice"]}}


def built_club(source: dict[str, Any]) -> tuple[Built | None, list[str]]:
    outcome = build(club(source), catalogue=INTERFACES, within=NodePath(), file_node=FILE)
    return outcome.value, [f.summary for f in outcome.findings]


def test_a_holder_takes_every_implementation_of_a_contract_line_it_accepts() -> None:
    group = {"kind": "source/group", "version": "0.1.0", "spec": {"group": "eng"}}
    for source, model in (
        (listed("0.1.0"), ListSource(members=("alice",))),
        (listed("0.2.0"), ListSource(members=("alice",))),  # a newer line of contract 0.1
        (group, GroupSource(group="eng")),  # another implementation, which no holder names
    ):
        top, findings = built_club(source)
        assert findings == []
        assert top is not None
        assert top.children[0].built.placed.spec == model


def test_an_implementation_of_a_contract_line_it_doesnt_accept_names_what_was_written() -> None:
    _, findings = built_club(listed("0.3.0"))
    assert findings == [
        "club 0.1 accepts source 0.1 here, not source/list 0.3, which implements 0.2"
    ]


@pytest.mark.parametrize("version", ["0.1.0", "0.2.0", "oops"])
def test_a_contract_is_never_written_as_an_object(version: str) -> None:
    _, findings = built_club({"kind": "source", "version": version, "spec": {}})
    assert findings == ["source is an interface: write one of source/group, source/list"]


class Pair(Spec):
    left: Annotated[Held | None, Holds("widget")] = None
    right: Annotated[Held | None, Holds("widget")] = None


PAIRS = Catalogue.build(
    [
        Kind(
            name="pair",
            role=Role.OBJECT,
            model=Pair,
            versions=(
                Version(
                    line="0.1",
                    spec=Pair,
                    accepts={"left": {"widget": ("0.1",)}, "right": {"widget": ("0.2",)}},
                ),
            ),
        ),
        Kind(
            name="widget",
            role=Role.OBJECT,
            model=Widget,
            versions=(Version(line="0.1", spec=Widget), Version(line="0.2", spec=Widget)),
        ),
    ]
)


def test_each_field_takes_the_lines_it_accepts_though_another_holds_the_same_kind() -> None:
    pair = {
        "kind": "pair",
        "version": "0.1.0",
        "handle": "p",
        "spec": {"left": widget("a", "0.2.0"), "right": widget("b", "0.2.0")},
    }
    outcome = build(pair, catalogue=PAIRS, within=NodePath(), file_node=FILE)
    assert [(f.code, str(f.at)) for f in outcome.findings] == [
        (Code.VERSION_NOT_ACCEPTED, "spec.left")
    ]


class Box(Spec):
    widgets: Annotated[Many[Held], Holds("widget")] = ()


class Crate(Spec):
    boxes: Many[Box] = ()
    loose: Annotated[Held | None, Holds("widget")] = None


CRATES = Catalogue.build(
    [
        Kind(
            name="crate",
            role=Role.OBJECT,
            model=Crate,
            versions=(
                Version(
                    line="0.1",
                    spec=Crate,
                    accepts={"boxes.widgets": {"widget": ("0.2",)}, "loose": {"widget": ("0.1",)}},
                ),
            ),
        ),
        Kind(
            name="widget",
            role=Role.OBJECT,
            model=Widget,
            versions=(Version(line="0.1", spec=Widget), Version(line="0.2", spec=Widget)),
        ),
    ]
)


def test_a_field_in_a_list_of_models_takes_what_its_path_accepts_whatever_the_index() -> None:
    crate = {
        "kind": "crate",
        "version": "0.1.0",
        "handle": "c",
        "spec": {
            "boxes": [{"widgets": [widget("a", "0.2.0")]}, {"widgets": [widget("b", "0.1.0")]}],
            "loose": widget("c", "0.2.0"),
        },
    }
    outcome = build(crate, catalogue=CRATES, within=NodePath(), file_node=FILE)
    assert [(f.code, str(f.at)) for f in outcome.findings] == [
        (Code.VERSION_NOT_ACCEPTED, "spec.boxes[1].widgets[0]"),
        (Code.VERSION_NOT_ACCEPTED, "spec.loose"),
    ]
