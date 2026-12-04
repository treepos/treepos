"""Refs in the walk: a ref's file is read where the ref stands, as if written there."""

import json
from typing import Annotated, Any

from tests.support.walk import written

from treepos.adapters.memory_source import MemorySource
from treepos.adapters.renderer_none.renderer import NoneRenderer
from treepos.core.codes import Code
from treepos.core.files import Branch, FileAt
from treepos.core.findings import Finding
from treepos.core.paths import FieldPath, NodePath
from treepos.framework.built import Built
from treepos.framework.catalogue import Catalogue
from treepos.framework.holds import Held, Holds
from treepos.framework.kind import Kind, Role, Version
from treepos.framework.many import Many
from treepos.framework.spec import Spec
from treepos.kinds.policy import POLICY
from treepos.kinds.ref import REF
from treepos.kinds.ref.file import REF_FILE
from treepos.kinds.ref.repo import REF_REPO
from treepos.kinds.renderer import RENDERER
from treepos.kinds.renderer.none import RENDERER_NONE
from treepos.kinds.renderer.spec_0_1 import RendererSpec0_1
from treepos.kinds.revision import REVISION
from treepos.kinds.revision.branch import REVISION_BRANCH
from treepos.kinds.revision.commit import REVISION_COMMIT
from treepos.phases.compile.read import MAX_HOPS, read_file
from treepos.phases.compile.reading import Reading

MAIN = Branch("main")
BASE = FileAt("org-tree", MAIN, ".treepos/base.yaml")
ACME = NodePath(("acme",))


class Realm(Spec):
    realms: Annotated[Many[Held], Holds("realm")] = ()
    widgets: Annotated[Many[Held], Holds("widget")] = ()
    featured: Annotated[Held | None, Holds("widget")] = None  # accepts widget 0.2, unlike widgets


class FancySpec(RendererSpec0_1):
    pass


class Widget(Spec):
    size: int = 1


CATALOGUE = Catalogue.build(
    [
        POLICY,
        REF,
        REF_FILE,
        REF_REPO,
        RENDERER,
        RENDERER_NONE,
        Kind(  # a renderer no adapter runs here
            name="renderer/fancy",
            role=Role.VALUE,
            model=FancySpec,
            versions=(Version(line="0.1", spec=FancySpec, contract="0.1"),),
        ),
        REVISION,
        REVISION_BRANCH,
        REVISION_COMMIT,
        Kind(
            name="realm",
            role=Role.OBJECT,
            model=Realm,
            node=True,
            versions=(
                Version(
                    line="0.1",
                    spec=Realm,
                    accepts={
                        "realms": {"realm": ("0.1",)},
                        "widgets": {"widget": ("0.1",)},
                        "featured": {"widget": ("0.2",)},
                    },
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


def yaml(document: dict[str, Any]) -> str:
    """A document as YAML text: JSON is YAML 1.2."""
    return json.dumps(document)


def read(files: dict[FileAt, dict[str, Any] | str]) -> tuple[Built | None, list[Finding]]:
    repos: dict[str, dict[Any, dict[str, str]]] = {}
    for at, content in files.items():
        text = content if isinstance(content, str) else yaml(content)
        repos.setdefault(at.repo, {}).setdefault(at.revision, {})[at.path] = text
    reading = Reading(
        catalogue=CATALOGUE,
        source=MemorySource(repos),
        renderers={"renderer/none": NoneRenderer()},
    )
    outcome = read_file(BASE, reading, renderer="renderer/none", within=NodePath(), file_node=ACME)
    return outcome.value, list(outcome.findings)


def realm(handle: str, **spec: Any) -> dict[str, Any]:
    return written("realm", handle, **spec)


def widget(handle: str, version: str = "0.1.0", **spec: Any) -> dict[str, Any]:
    return written("widget", handle, **spec) | {"version": version}


def file_ref(handle: str, file: str) -> dict[str, Any]:
    return written("ref/file", handle, file=file)


DOCS = BASE.beside("widgets/docs.yaml")


def test_a_refs_file_is_read_where_the_ref_stands() -> None:
    top, findings = read(
        {BASE: realm("acme", widgets=[file_ref("docs", "widgets/docs.yaml")]), DOCS: widget("docs")}
    )
    assert findings == []
    assert top is not None
    [docs] = top.children
    assert (docs.at, docs.built.placed.handle) == (FieldPath(("widgets", 0)), "docs")


def test_each_object_remembers_where_it_was_written() -> None:
    top, _ = read(
        {BASE: realm("acme", widgets=[file_ref("docs", "widgets/docs.yaml")]), DOCS: widget("docs")}
    )
    assert top is not None
    docs = top.children[0].built
    assert (top.file, top.at, top.file_node) == (BASE, FieldPath(), ACME)
    assert (docs.file, docs.at, docs.file_node) == (DOCS, FieldPath(), ACME)
    assert docs.lines[""] == 1


def test_a_refs_file_is_an_input_of_the_node_that_refs_it() -> None:
    _, [finding] = read(
        {
            BASE: realm("acme", widgets=[file_ref("docs", "widgets/docs.yaml")]),
            DOCS: widget("docs", size="big"),
        }
    )
    assert (finding.node, finding.file, finding.at) == (ACME, DOCS, FieldPath(("spec", "size")))
    assert finding.line == 1


def test_a_ref_to_a_node_reads_that_nodes_entry_file_as_its_own() -> None:
    sub = BASE.beside("realms/sub.yaml")
    top, findings = read(
        {
            BASE: realm("acme", realms=[file_ref("sub", "realms/sub.yaml")]),
            sub: realm("sub", widgets=[widget("w", size="big")]),
        }
    )
    assert [(f.node, f.file) for f in findings] == [(ACME.child("sub"), sub)]
    assert top is not None
    assert top.children[0].built.node == ACME.child("sub")


def test_a_repo_ref_reads_another_repo_at_its_revision() -> None:
    elsewhere = FileAt("widgets", MAIN, "docs.yaml")
    ref = written(
        "ref/repo",
        "docs",
        repo="widgets",
        path="docs.yaml",
        at=written("revision/branch", name="main"),
    )
    top, findings = read({BASE: realm("acme", widgets=[ref]), elsewhere: widget("docs", size=3)})
    assert findings == []
    assert top is not None
    assert top.children[0].built.placed.spec == Widget(size=3)


def test_a_refs_file_must_hold_an_object_with_the_refs_handle() -> None:
    top, [finding] = read(
        {
            BASE: realm("acme", widgets=[file_ref("docs", "widgets/docs.yaml")]),
            DOCS: widget("other"),
        }
    )
    assert (finding.code, finding.at, finding.file) == (
        Code.SCHEMA_INVALID,
        FieldPath(("spec", "widgets", 0)),
        BASE,
    )
    assert finding.summary == "the ref's file holds other, not docs"
    assert top is not None
    assert top.children == ()


def test_a_refs_file_must_hold_what_the_field_holds_at_an_accepted_version() -> None:
    _, findings = read(
        {
            BASE: realm("acme", widgets=[file_ref("docs", "widgets/docs.yaml")]),
            DOCS: widget("docs", version="0.2.0"),
        }
    )
    assert [f.code for f in findings] == [Code.VERSION_NOT_ACCEPTED]


def test_a_refs_file_is_checked_against_what_the_field_the_ref_stands_in_accepts() -> None:
    _, findings = read(
        {
            BASE: realm("acme", featured=file_ref("docs", "widgets/docs.yaml")),
            DOCS: widget("docs", version="0.2.0"),
        }
    )
    assert findings == []


def test_a_refs_file_that_cant_be_read_is_reported_at_the_ref_for_its_node() -> None:
    top, [finding] = read({BASE: realm("acme", widgets=[file_ref("docs", "widgets/docs.yaml")])})
    assert (finding.code, finding.node, finding.file, finding.at) == (
        Code.REF_UNREADABLE,
        ACME,
        BASE,  # the error goes to the file holding the ref, whose writers wrote it
        FieldPath(("spec", "widgets", 0)),
    )
    assert finding.summary.startswith(f"{DOCS} can't be read")
    assert top is not None
    assert top.children == ()


def test_a_refs_file_that_isnt_yaml_is_a_render_error_in_that_file() -> None:
    _, [finding] = read(
        {
            BASE: realm("acme", widgets=[file_ref("docs", "widgets/docs.yaml")]),
            DOCS: "a: [1\nb: 2\n",
        }
    )
    assert (finding.code, finding.node, finding.file, finding.line) == (
        Code.RENDER_ERROR,
        ACME,
        DOCS,
        2,
    )


def test_a_refs_file_must_hold_the_kind_its_field_holds() -> None:
    _, findings = read(
        {BASE: realm("acme", widgets=[file_ref("docs", "widgets/docs.yaml")]), DOCS: realm("docs")}
    )
    assert [(f.code, f.at, f.summary) for f in findings] == [
        (
            Code.SCHEMA_INVALID,
            FieldPath(("spec", "widgets", 0)),
            "this field holds widget, not realm",
        )
    ]


def test_a_file_holds_an_object_never_a_ref_to_one() -> None:
    _, findings = read(
        {
            BASE: realm("acme", widgets=[file_ref("docs", "widgets/docs.yaml")]),
            DOCS: file_ref("docs", "x.yaml"),
        }
    )
    assert [(f.code, f.file, f.summary) for f in findings] == [
        (Code.SCHEMA_INVALID, DOCS, "a file holds an object, never a ref to one")
    ]


def test_a_refs_own_fields_are_never_refs() -> None:
    ref = written("ref/file", "docs", file="widgets/docs.yaml", renderer=file_ref("r", "r.yaml"))
    _, findings = read({BASE: realm("acme", widgets=[ref]), DOCS: widget("docs")})
    assert [(f.code, f.at, f.summary) for f in findings] == [
        (
            Code.SCHEMA_INVALID,
            FieldPath(("spec", "widgets", 0, "spec", "renderer")),
            "a ref's own fields are never refs",
        )
    ]


def test_a_renderer_with_nothing_to_run_it_is_not_allowed() -> None:
    renderer = written("renderer/fancy")
    ref = written("ref/file", "docs", file="widgets/docs.yaml", renderer=renderer)
    _, findings = read({BASE: realm("acme", widgets=[ref]), DOCS: widget("docs")})
    assert [(f.code, f.at, f.summary) for f in findings] == [
        (
            Code.RENDERER_NOT_ALLOWED,
            FieldPath(("spec", "widgets", 0)),
            "renderer/fancy isn't a renderer this runner runs",
        )
    ]


def test_a_ref_pointing_out_of_its_repo_is_refused_where_its_written() -> None:
    _, [finding] = read({BASE: realm("acme", widgets=[file_ref("docs", "../../x.yaml")])})
    assert (finding.code, finding.at, finding.file) == (
        Code.SCHEMA_INVALID,
        FieldPath(("spec", "widgets", 0, "spec")),
        BASE,
    )
    assert "points nowhere" in finding.summary


def realm_file(name: str) -> FileAt:
    return BASE.beside(f"realms/{name}.yaml")


def test_a_ref_back_to_a_file_on_its_own_line_is_a_cycle_naming_every_step() -> None:
    a, b = realm_file("a"), realm_file("b")
    _, findings = read(
        {
            BASE: realm("acme", realms=[file_ref("a", "realms/a.yaml")]),
            a: realm("a", realms=[file_ref("b", "b.yaml")]),
            b: realm("b", realms=[file_ref("a", "a.yaml")]),
        }
    )
    [cycle] = findings
    assert (cycle.code, cycle.node, cycle.file, cycle.at) == (
        Code.REF_CYCLE,
        ACME.child("a").child("b"),  # the node whose file holds the ref, which holds it
        b,
        FieldPath(("spec", "realms", 0)),
    )
    assert cycle.summary == f"{b} refs {a}, already read on this line: {BASE} → {a} → {b} → {a}"


def test_the_same_file_on_two_separate_lines_is_no_cycle() -> None:
    shared = realm_file("shared")
    _, findings = read(
        {
            BASE: realm(
                "acme",
                realms=[file_ref("a", "realms/a.yaml"), file_ref("b", "realms/b.yaml")],
            ),
            realm_file("a"): realm("a", widgets=[file_ref("docs", "shared.yaml")]),
            realm_file("b"): realm("b", widgets=[file_ref("docs", "shared.yaml")]),
            shared: widget("docs"),
        }
    )
    assert findings == []


def test_a_line_deeper_than_the_engines_cap_is_refused_at_the_ref_too_far() -> None:
    files: dict[FileAt, dict[str, Any] | str] = {
        BASE: realm("acme", realms=[file_ref("r1", "realms/r1.yaml")])
    }
    for hop in range(1, MAX_HOPS + 4):
        files[realm_file(f"r{hop}")] = realm(
            f"r{hop}", realms=[file_ref(f"r{hop + 1}", f"r{hop + 1}.yaml")]
        )
    _, findings = read(files)
    [deep] = [f for f in findings if f.code is Code.REF_DEPTH_EXCEEDED]
    # the top file is hop 1, so the last file read is r{MAX_HOPS - 1}, and its ref is one too many
    chain = tuple(f"r{hop}" for hop in range(1, MAX_HOPS))
    assert (deep.file, deep.node) == (realm_file(chain[-1]), NodePath(("acme", *chain)))
    hops = f"hop {MAX_HOPS + 1} on its line, past the cap of {MAX_HOPS}"
    assert deep.summary == f"this ref would be {hops}"


def test_a_policys_child_may_be_a_ref_whose_file_is_read_in_the_policys_place() -> None:
    policy = written("policy", "docs-policy", child=file_ref("docs", "widgets/docs.yaml"))
    top, findings = read({BASE: realm("acme", widgets=[policy]), DOCS: widget("docs", size=2)})
    assert findings == []
    assert top is not None
    [held] = top.children
    assert (held.at, held.built.placed.spec) == (FieldPath(("widgets", 0)), Widget(size=2))
    assert [(w.placed.handle, w.file) for w in held.built.wrapped_by] == [("docs-policy", BASE)]
    assert held.built.wrapped_by[0].lines  # so a finding about the policy names its line


def test_a_file_a_ref_brings_in_may_hold_a_policy_whose_child_the_ref_takes() -> None:
    policy = written("policy", "docs-policy", child=widget("docs", size=2))
    top, findings = read(
        {BASE: realm("acme", widgets=[file_ref("docs", "widgets/docs.yaml")]), DOCS: policy}
    )
    assert findings == []
    assert top is not None
    [held] = top.children
    assert (held.built.placed.handle, held.built.file) == ("docs", DOCS)
    assert [(w.placed.handle, w.file) for w in held.built.wrapped_by] == [("docs-policy", DOCS)]


def test_a_policy_in_a_refs_file_around_what_the_field_doesnt_take_is_refused() -> None:
    policy = written("policy", "docs-policy", child=realm("docs"))
    _, findings = read(
        {BASE: realm("acme", widgets=[file_ref("docs", "widgets/docs.yaml")]), DOCS: policy}
    )
    assert [f.summary for f in findings] == ["this field holds widget, not realm"]


DENY_REFS = {"handle": "no-refs", "match": {"kind": "ref/*"}, "deny": True}


def test_a_ref_a_policy_above_refuses_is_never_fetched() -> None:
    policy = written("policy", "p", rules=[DENY_REFS], child=file_ref("docs", "widgets/docs.yaml"))
    top, findings = read({BASE: realm("acme", widgets=[policy])})  # docs.yaml isn't there
    assert [(f.code, str(f.at), f.summary) for f in findings] == [
        (
            Code.POLICY_VIOLATION,
            "spec.widgets[0].spec.child",
            "rule no-refs of policy p, by acme, denies ref/file docs",
        )
    ]
    assert top is not None
    assert top.children == ()


def test_a_rules_checks_run_on_a_refs_own_fields_before_its_fetched() -> None:
    only_widgets = {
        "handle": "widget-files",
        "match": {"kind": "ref/file"},
        "validate": [{"path": "file", "glob": ["widgets/*"]}],
    }
    docs = written("policy", "p", rules=[only_widgets], child=file_ref("docs", "widgets/docs.yaml"))
    _, findings = read({BASE: realm("acme", widgets=[docs]), DOCS: widget("docs")})
    assert [f.code for f in findings if f.code is Code.POLICY_VIOLATION] == []
    elsewhere = written("policy", "p", rules=[only_widgets], child=file_ref("docs", "docs.yaml"))
    _, findings = read({BASE: realm("acme", widgets=[elsewhere])})
    assert [f.summary for f in findings] == [
        "ref/file docs's file fails rule widget-files of policy p, by acme"
    ]


def test_a_ref_in_a_file_a_policys_child_brings_in_is_below_the_policy_too() -> None:
    inner_only = DENY_REFS | {"match": {"kind": "ref/*", "handle": "inner"}}
    sub = BASE.beside("sub.yaml")
    policy = written("policy", "p", rules=[inner_only], child=file_ref("sub", "sub.yaml"))
    files: dict[FileAt, dict[str, Any] | str] = {
        BASE: realm("acme", realms=[policy]),
        sub: realm("sub", widgets=[file_ref("inner", "widgets/docs.yaml")]),
        DOCS: widget("inner"),
    }
    _, findings = read(files)
    assert [f.summary for f in findings] == [
        "rule no-refs of policy p, by acme, denies ref/file inner"
    ]


def test_a_ref_in_the_file_of_a_node_a_policys_ref_brings_in_is_at_depth_0() -> None:
    at_the_child = DENY_REFS | {"match": {"kind": "ref/*", "handle": "inner", "depth": 0}}
    sub = BASE.beside("sub.yaml")
    policy = written("policy", "p", rules=[at_the_child], child=file_ref("sub", "sub.yaml"))
    files: dict[FileAt, dict[str, Any] | str] = {
        BASE: realm("acme", realms=[policy]),
        sub: realm("sub", widgets=[file_ref("inner", "widgets/docs.yaml")]),
        DOCS: widget("inner"),
    }
    _, findings = read(files)
    assert [f.summary for f in findings] == [
        "rule no-refs of policy p, by acme, denies ref/file inner"
    ]


def test_the_ref_a_policys_child_is_is_the_childs_own_at_depth_0() -> None:
    own = DENY_REFS | {"match": {"kind": "ref/*", "depth": 0}}
    policy = written("policy", "p", rules=[own], child=file_ref("sub", "sub.yaml"))
    _, findings = read({BASE: realm("acme", realms=[policy])})
    assert [f.summary for f in findings] == [
        "rule no-refs of policy p, by acme, denies ref/file sub"
    ]
