"""A pass-through, such as a policy, in the walk: checked as itself, its child held in its place."""

from typing import Annotated, Any

from tests.support.accepts import accepting
from tests.support.walk import built, written

from treepos.core.codes import Code
from treepos.core.paths import FieldPath, NodePath
from treepos.framework.built import Built
from treepos.framework.catalogue import Catalogue
from treepos.framework.holds import Held, Holds
from treepos.framework.kind import Kind, Role, Version
from treepos.framework.many import Many
from treepos.framework.spec import Spec
from treepos.phases.compile.walk import build
from treepos.phases.desired.runner import desired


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
            versions=(Version(line="0.1", spec=Widget),),
        ),
        Kind(
            name="wrap",
            role=Role.PASS_THROUGH,
            model=Wrap,
            versions=(Version(line="0.1", spec=Wrap),),
        ),
    ]
)
FILE = NodePath(("acme",))


def doc(kind: str, handle: str, **spec: Any) -> dict[str, Any]:
    return {"kind": kind, "version": "0.1.0", "handle": handle, "spec": spec}


def walked(document: object) -> tuple[Built | None, list[tuple[Code, str]]]:
    outcome = build(document, catalogue=CATALOGUE, within=NodePath(), file_node=FILE)
    return outcome.value, [(f.code, str(f.at)) for f in outcome.findings]


def test_a_childs_place_is_kept_and_what_wraps_it_comes_with_it_outermost_first() -> None:
    inner = doc("wrap", "inner", note="b", child=doc("widget", "w", size=3))
    top, findings = walked(
        doc("realm", "acme", widgets=[doc("wrap", "outer", note="a", child=inner)])
    )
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
    top, _ = walked(doc("realm", "acme", realms=[doc("wrap", "p", child=doc("realm", "sub"))]))
    assert top is not None
    sub = top.children[0].built
    assert (sub.node, sub.wrapped_by[0].node) == (FILE.child("sub"), FILE)


def test_a_child_is_held_as_the_position_takes_it_as_if_written_there() -> None:
    top, findings = walked(
        doc("realm", "acme", widgets=[doc("wrap", "p", child=doc("realm", "r"))])
    )
    assert findings == [(Code.SCHEMA_INVALID, "spec.widgets[0].spec.child")]
    assert top is not None
    assert top.children == ()


def test_a_broken_wrapper_or_child_is_left_out_with_its_findings() -> None:
    _, findings = walked(
        doc("realm", "acme", widgets=[doc("wrap", "p", note=3, child=doc("widget", "w"))])
    )
    assert findings == [(Code.SCHEMA_INVALID, "spec.widgets[0].spec.note")]
    _, findings = walked(
        doc("realm", "acme", widgets=[doc("wrap", "p", child=doc("widget", "w", size="big"))])
    )
    assert findings == [(Code.SCHEMA_INVALID, "spec.widgets[0].spec.child.spec.size")]


def test_a_policy_around_a_team_keeps_the_team_where_it_was_written() -> None:
    team = written("team", "devs", github={"name": "devs"})
    policy = written("policy", "devs-policy", child=team)
    org, findings = built(
        written(
            "organization",
            "acme",
            github={"login": "acme", "owners": ["will"]},
            break_glass=["will"],
            teams=[policy],
        )
    )
    assert findings == []
    assert org is not None
    [held] = org.children
    assert (held.at, held.built.placed.handle) == (FieldPath(("teams", 0)), "devs")
    assert [w.placed.definition.name for w in held.built.wrapped_by] == ["policy"]


def test_a_team_wrapped_in_a_policy_is_still_wanted_of_github() -> None:
    team = written("team", "devs", github={"name": "devs"})
    org, _ = built(
        written(
            "organization",
            "acme",
            github={"login": "acme", "owners": ["will"]},
            break_glass=["will"],
            teams=[written("policy", "devs-policy", child=team)],
        )
    )
    assert org is not None
    assert [w.model.name for w in desired(org) if w.type.name == "team"] == ["devs"]
