"""Refs in the walk: a ref's file is read where the ref stands, as if written there."""

import inspect
import json
import sys
from collections.abc import Iterator, Sequence
from functools import partial
from typing import Annotated, Any

import pytest
from tests.support.walk import in_acme, read_files, written

from treepos.adapters.renderer_none.renderer import NoneRenderer
from treepos.core.codes import Code
from treepos.core.files import Branch, FileAt
from treepos.core.findings import Finding
from treepos.core.paths import FieldPath, NodePath
from treepos.framework.built import Built
from treepos.framework.catalogue import Catalogue
from treepos.framework.holds import Held, Holds
from treepos.framework.kind import Kind, Role
from treepos.framework.many import Many
from treepos.framework.parts import InFull
from treepos.framework.pass_through import Wrapping
from treepos.framework.placed import Placed
from treepos.framework.problem import Problem
from treepos.framework.spec import Spec
from treepos.kinds.ref import REF
from treepos.kinds.ref.file import REF_FILE
from treepos.kinds.ref.repo import REF_REPO
from treepos.kinds.renderer import RENDERER
from treepos.kinds.renderer.none import RENDERER_NONE
from treepos.kinds.renderer.spec import RendererSpec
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


class Holder(Spec):
    realm: Annotated[Held, Holds("realm")]


class FancySpec(RendererSpec):
    pass


class Widget(Spec):
    size: int = 1


class Wrap(Spec):
    """A pass-through that refuses the object below it with the handle it's told to."""

    refuses: str | None = None
    child: Held


def refusing(chain: Sequence[Wrapping], placed: Placed[Any]) -> Iterator[Problem]:
    for wrapping in chain:
        if wrapping.wrapper.placed.spec.refuses == placed.handle:
            yield Problem(Code.POLICY_VIOLATION, {"problem": "no refs here"})


CATALOGUE = Catalogue.build(
    [
        Kind(name="wrap", role=Role.PASS_THROUGH, spec=Wrap, bounds=refusing),
        REF,
        REF_FILE,
        REF_REPO,
        RENDERER,
        RENDERER_NONE,
        Kind(  # a renderer no adapter runs here
            name="renderer/fancy",
            role=Role.VALUE,
            spec=FancySpec,
        ),
        REVISION,
        REVISION_BRANCH,
        REVISION_COMMIT,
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
        Kind(  # an object that's no node, holding one
            name="holder",
            role=Role.OBJECT,
            spec=Holder,
        ),
    ]
)


def yaml(document: dict[str, Any]) -> str:
    """A document as YAML text: JSON is YAML 1.2."""
    return json.dumps(document)


def read(
    files: dict[FileAt, dict[str, Any] | str], *, in_full: InFull | None = None
) -> tuple[Built | None, list[Finding]]:
    texts = {at: c if isinstance(c, str) else yaml(c) for at, c in files.items()}
    outcome = read_files(texts, BASE, catalogue=CATALOGUE, file_node=ACME, in_full=in_full)
    return outcome.value, list(outcome.findings)


realm, widget, wrap = (partial(written, kind) for kind in ("realm", "widget", "wrap"))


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


def test_a_repo_named_on_its_own_is_read_as_named_in_full_once_thats_known() -> None:
    elsewhere = FileAt("acme/widgets", MAIN, "docs.yaml")
    ref = written(
        "ref/repo",
        "docs",
        repo="widgets",
        path="docs.yaml",
        at=written("revision/branch", name="main"),
    )
    files: dict[FileAt, dict[str, Any] | str] = {
        BASE: realm("acme", widgets=[ref]),
        elsewhere: widget("docs", size=3),
    }
    top, findings = read(files, in_full=in_acme)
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
    assert "holds other, not docs" in finding.summary  # which handle it held is what's reported
    assert top is not None
    assert top.children == ()


@pytest.mark.parametrize(
    ("held", "problem"),
    [
        (written("realm", "other"), "the ref's file holds other, not sub"),
        (written("widget", "sub"), "this field holds realm, not widget"),
    ],
    ids=["another handle", "another kind"],
)
def test_a_child_nodes_file_holding_the_wrong_object_is_that_nodes_error_not_the_one_aboves(
    held: dict[str, Any], problem: str
) -> None:
    sub = FileAt("org-tree", MAIN, ".treepos/sub.yaml")
    _, [finding] = read({BASE: realm("acme", realms=[file_ref("sub", "sub.yaml")]), sub: held})
    assert (finding.node, finding.file, finding.summary) == (ACME.child("sub"), BASE, problem)


@pytest.mark.parametrize(
    "held",
    [
        written("realm", "other", realms=[file_ref("inner", "missing.yaml")]),
        written(
            "wrap", child=written("realm", "other", realms=[file_ref("inner", "missing.yaml")])
        ),
        written("holder", "sub", realm=file_ref("other", "missing.yaml")),
    ],
    ids=["another handle", "another handle, wrapped", "another kind"],
)
def test_nothing_in_a_child_nodes_file_holding_the_wrong_object_is_the_error_of_a_node_beside_it(
    held: dict[str, Any],
) -> None:
    sub = BASE.beside("sub.yaml")
    beside = realm("other", realms=[realm("inner")])
    top, findings = read(
        {BASE: realm("acme", realms=[beside, file_ref("sub", "sub.yaml")]), sub: held}
    )
    assert [f.node for f in findings] == [ACME.child("sub")]
    assert top is not None
    assert [child.built.placed.handle for child in top.children] == ["other"]


def test_a_refs_file_that_cant_be_read_is_reported_at_the_ref_for_its_node() -> None:
    top, [finding] = read({BASE: realm("acme", widgets=[file_ref("docs", "widgets/docs.yaml")])})
    assert (finding.code, finding.node, finding.file, finding.at) == (
        Code.REF_UNREADABLE,
        ACME,
        BASE,  # the error goes to the file holding the ref, whose writers wrote it
        FieldPath(("spec", "widgets", 0)),
    )
    assert finding.params["file"] == str(DOCS)
    assert top is not None
    assert top.children == ()


def test_a_ref_to_a_folder_is_reported_at_the_ref_as_not_a_file() -> None:
    written: dict[FileAt, dict[str, Any] | str] = {
        BASE: realm("acme", widgets=[file_ref("docs", "widgets")]),
        DOCS: widget("docs"),
    }
    _, [finding] = read(written)
    assert (finding.code, finding.file, finding.at) == (
        Code.REF_NOT_A_FILE,
        BASE,
        FieldPath(("spec", "widgets", 0)),
    )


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


def test_a_refs_file_is_held_to_what_the_field_holds_at_the_ref() -> None:
    top, findings = read(
        {BASE: realm("acme", widgets=[file_ref("docs", "widgets/docs.yaml")]), DOCS: realm("docs")}
    )
    assert [(f.code, f.at, f.file) for f in findings] == [
        (Code.SCHEMA_INVALID, FieldPath(("spec", "widgets", 0)), BASE)
    ]
    assert top is not None
    assert top.children == ()


MORE = BASE.beside("widgets/more.yaml")


def test_a_file_may_hold_just_a_ref_whose_file_is_read_in_its_place() -> None:
    top, findings = read(
        {
            BASE: realm("acme", widgets=[file_ref("docs", "widgets/docs.yaml")]),
            DOCS: file_ref("docs", "more.yaml"),
            MORE: widget("docs", size=2),
        }
    )
    assert findings == []
    assert top is not None
    [held] = top.children
    assert (held.at, held.built.placed.spec, held.built.file) == (
        FieldPath(("widgets", 0)),
        Widget(size=2),
        MORE,
    )


def test_files_holding_just_refs_may_follow_one_another() -> None:
    files: dict[FileAt, dict[str, Any] | str] = {
        BASE: realm("acme", widgets=[file_ref("docs", "widgets/docs.yaml")]),
        DOCS: file_ref("docs", "a.yaml"),
        BASE.beside("widgets/a.yaml"): file_ref("docs", "b.yaml"),
        BASE.beside("widgets/b.yaml"): widget("docs", size=3),
    }
    top, findings = read(files)
    assert findings == []
    assert top is not None
    assert top.children[0].built.placed.spec == Widget(size=3)


def test_a_child_nodes_entry_file_holding_just_a_ref_makes_the_next_that_nodes_entry() -> None:
    sub, after = realm_file("sub"), realm_file("after")
    top, findings = read(
        {
            BASE: realm("acme", realms=[file_ref("sub", "realms/sub.yaml")]),
            sub: file_ref("sub", "after.yaml"),
            after: realm("sub", widgets=[widget("w", size="big")]),
        }
    )
    assert [(f.node, f.file) for f in findings] == [(ACME.child("sub"), after)]
    assert top is not None
    assert top.children[0].built.node == ACME.child("sub")


def test_a_file_holding_just_a_ref_brings_in_what_the_ref_above_it_names() -> None:
    _, findings = read(
        {
            BASE: realm("acme", widgets=[file_ref("docs", "widgets/docs.yaml")]),
            DOCS: file_ref("other", "more.yaml"),
            MORE: widget("other"),
        }
    )
    assert [(f.code, f.file, f.at) for f in findings] == [
        (Code.SCHEMA_INVALID, BASE, FieldPath(("spec", "widgets", 0)))
    ]
    assert "holds other, not docs" in findings[0].summary


def test_a_child_nodes_entry_file_forwarding_to_another_object_is_that_nodes_error() -> None:
    sub, after = realm_file("sub"), realm_file("after")
    _, findings = read(
        {
            BASE: realm("acme", realms=[file_ref("sub", "realms/sub.yaml")]),
            sub: file_ref("other", "after.yaml"),
            after: realm("other"),
        }
    )
    assert [(f.code, f.node, f.file) for f in findings] == [
        (Code.SCHEMA_INVALID, ACME.child("sub"), BASE)
    ]
    assert "holds other, not sub" in findings[0].summary


def test_a_file_holding_just_a_ref_is_held_to_what_the_field_holds() -> None:
    sub, after = realm_file("sub"), realm_file("after")
    _, findings = read(
        {
            BASE: realm("acme", realms=[file_ref("sub", "realms/sub.yaml")]),
            sub: file_ref("sub", "after.yaml"),
            after: widget("sub"),
        }
    )
    assert [(f.code, f.node) for f in findings] == [(Code.SCHEMA_INVALID, ACME.child("sub"))]


def test_a_pass_through_atop_a_child_nodes_entry_file_may_wrap_a_ref() -> None:
    sub, after = realm_file("sub"), realm_file("after")
    top, findings = read(
        {
            BASE: realm("acme", realms=[file_ref("sub", "realms/sub.yaml")]),
            sub: wrap("w", child=file_ref("sub", "after.yaml")),
            after: realm("sub", widgets=[widget("x", size="big")]),
        }
    )
    assert [(f.node, f.file) for f in findings] == [(ACME.child("sub"), after)]
    assert top is not None
    [held] = top.children
    assert held.built.node == ACME.child("sub")
    assert [w.placed.handle for w in held.built.wrapped_by] == ["w"]


def test_a_file_holding_just_a_ref_to_itself_is_a_cycle() -> None:
    _, findings = read(
        {
            BASE: realm("acme", widgets=[file_ref("docs", "widgets/docs.yaml")]),
            DOCS: file_ref("docs", "docs.yaml"),
        }
    )
    assert [(f.code, f.file) for f in findings] == [(Code.REF_CYCLE, DOCS)]


def test_a_pass_through_standing_as_a_files_object_may_wrap_a_ref() -> None:
    top, findings = read(
        {
            BASE: realm("acme", widgets=[file_ref("docs", "widgets/docs.yaml")]),
            DOCS: wrap("docs-wrap", child=file_ref("docs", "more.yaml")),
            MORE: widget("docs", size=2),
        }
    )
    assert findings == []
    assert top is not None
    [held] = top.children
    assert (held.built.placed.spec, held.built.file) == (Widget(size=2), MORE)
    assert [(w.placed.handle, w.file) for w in held.built.wrapped_by] == [("docs-wrap", DOCS)]


def test_a_ref_a_pass_through_standing_as_its_files_object_refuses_is_never_fetched() -> None:
    top, findings = read(  # more.yaml isn't there
        {
            BASE: realm("acme", widgets=[file_ref("docs", "widgets/docs.yaml")]),
            DOCS: wrap("docs-wrap", refuses="docs", child=file_ref("docs", "more.yaml")),
        }
    )
    assert [(f.code, f.file, f.at) for f in findings] == [
        (Code.POLICY_VIOLATION, DOCS, FieldPath(("spec", "child")))
    ]
    assert top is not None
    assert top.children == ()


def test_a_refs_own_fields_are_never_refs() -> None:
    ref = written("ref/file", "docs", file="widgets/docs.yaml", renderer=file_ref("r", "r.yaml"))
    _, findings = read({BASE: realm("acme", widgets=[ref]), DOCS: widget("docs")})
    assert [(f.code, f.at) for f in findings] == [
        (Code.SCHEMA_INVALID, FieldPath(("spec", "widgets", 0, "spec", "renderer")))
    ]
    assert "never refs" in findings[0].summary


def test_a_renderer_with_nothing_to_run_it_is_not_allowed() -> None:
    renderer = written("renderer/fancy")
    ref = written("ref/file", "docs", file="widgets/docs.yaml", renderer=renderer)
    _, findings = read({BASE: realm("acme", widgets=[ref]), DOCS: widget("docs")})
    assert [(f.code, f.at, dict(f.params)) for f in findings] == [
        (
            Code.RENDERER_NOT_ALLOWED,
            FieldPath(("spec", "widgets", 0)),
            {"renderer": "renderer/fancy"},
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
    assert dict(cycle.params) == {
        "file": str(b),
        "target": str(a),
        "steps": f"{BASE} → {a} → {b} → {a}",  # every file on the line, then the repeat
    }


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
    assert dict(deep.params) == {"hop": str(MAX_HOPS + 1), "cap": str(MAX_HOPS)}


def test_a_line_too_deep_to_read_short_of_the_cap_is_refused_at_the_ref_never_a_crash() -> None:
    files: dict[FileAt, dict[str, Any] | str] = {
        BASE: realm("acme", realms=[file_ref("r1", "realms/r1.yaml")])
    }
    for hop in range(1, MAX_HOPS - 2):  # a line short of the cap
        files[realm_file(f"r{hop}")] = realm(
            f"r{hop}", realms=[file_ref(f"r{hop + 1}", f"r{hop + 1}.yaml")]
        )
    limit = sys.getrecursionlimit()
    sys.setrecursionlimit(len(inspect.stack(0)) + 100)  # enough to start, never to finish
    try:
        _, findings = read(files)
    finally:
        sys.setrecursionlimit(limit)
    [deep] = [f for f in findings if f.code is Code.REF_DEPTH_EXCEEDED]
    assert int(deep.params["hop"]) < MAX_HOPS


def test_a_pass_throughs_child_may_be_a_ref_whose_file_is_read_in_the_pass_throughs_place() -> None:
    wrapper = wrap("docs-wrap", child=file_ref("docs", "widgets/docs.yaml"))
    top, findings = read({BASE: realm("acme", widgets=[wrapper]), DOCS: widget("docs", size=2)})
    assert findings == []
    assert top is not None
    [held] = top.children
    assert (held.at, held.built.placed.spec) == (FieldPath(("widgets", 0)), Widget(size=2))
    assert [(w.placed.handle, w.file) for w in held.built.wrapped_by] == [("docs-wrap", BASE)]
    assert held.built.wrapped_by[0].lines  # so a finding about the pass-through names its line


def test_a_file_a_ref_brings_in_may_hold_a_pass_through_whose_child_the_ref_takes() -> None:
    wrapper = wrap("docs-wrap", child=widget("docs", size=2))
    top, findings = read(
        {BASE: realm("acme", widgets=[file_ref("docs", "widgets/docs.yaml")]), DOCS: wrapper}
    )
    assert findings == []
    assert top is not None
    [held] = top.children
    assert (held.built.placed.handle, held.built.file) == ("docs", DOCS)
    assert [(w.placed.handle, w.file) for w in held.built.wrapped_by] == [("docs-wrap", DOCS)]


def test_a_pass_through_in_a_refs_file_around_what_the_field_doesnt_take_is_refused() -> None:
    wrapper = wrap("docs-wrap", child=realm("docs"))
    _, findings = read(
        {BASE: realm("acme", widgets=[file_ref("docs", "widgets/docs.yaml")]), DOCS: wrapper}
    )
    assert [(f.code, f.at, f.file) for f in findings] == [
        (Code.SCHEMA_INVALID, FieldPath(("spec", "widgets", 0)), BASE)
    ]


def test_a_ref_a_pass_through_above_refuses_is_never_fetched() -> None:
    wrapper = wrap("p", refuses="docs", child=file_ref("docs", "widgets/docs.yaml"))
    top, findings = read({BASE: realm("acme", widgets=[wrapper])})  # docs.yaml isn't there
    assert [(f.code, f.at) for f in findings] == [
        (Code.POLICY_VIOLATION, FieldPath(("spec", "widgets", 0, "spec", "child")))
    ]
    assert top is not None
    assert top.children == ()


def test_a_pass_through_above_also_gates_a_ref_in_a_file_a_ref_below_it_brings_in() -> None:
    wrapper = wrap("p", refuses="inner", child=file_ref("sub", "sub.yaml"))
    sub = BASE.beside("sub.yaml")
    _, findings = read(
        {
            BASE: realm("acme", realms=[wrapper]),
            sub: realm("sub", widgets=[file_ref("inner", "widgets/docs.yaml")]),
        }
    )
    assert [(f.code, f.file, f.at) for f in findings] == [
        (Code.POLICY_VIOLATION, sub, FieldPath(("spec", "widgets", 0)))
    ]


class Recorded:
    """A source over `files`, recording each read in `said`, where the top file's object is
    recorded too, as it's told it."""

    def __init__(self, files: dict[FileAt, str], said: list[str]) -> None:
        self.files, self.said = files, said

    def read(self, at: FileAt) -> str:
        self.said.append(f"read {at.path}")
        return self.files[at]


def read_top(
    files: dict[FileAt, dict[str, Any] | str],
) -> tuple[Built | None, list[str], list[Finding]]:
    """`BASE` read as the top file, holding a realm, the input of the node its object is: what it
    holds, each read and what the top object was told as, in order, and the findings."""
    said: list[str] = []
    texts = {at: c if isinstance(c, str) else yaml(c) for at, c in files.items()}
    reading = Reading(
        catalogue=CATALOGUE,
        source=Recorded(texts, said),
        renderers={"renderer/none": NoneRenderer()},
        default_renderer="renderer/none",
        told_top=lambda top: said.append(f"told {top.handle}"),
    )
    outcome = read_file(
        BASE,
        reading,
        renderer="renderer/none",
        within=NodePath(),
        file_node=None,
        holds=Holds("realm"),
        told=reading.told_top,
    )
    return outcome.value, said, list(outcome.findings)


def test_the_top_files_object_is_told_before_any_ref_in_it_is_read_and_no_other_is() -> None:
    refs = [file_ref("docs", "widgets/docs.yaml")]
    top, said, findings = read_top(
        {BASE: wrap("around", child=realm("acme", widgets=refs)), DOCS: widget("docs")}
    )
    assert (top is not None, findings) == (True, [])
    assert said == ["read .treepos/base.yaml", "told acme", "read .treepos/widgets/docs.yaml"]


ACME_FILE = BASE.beside("acme.yaml")


def test_a_top_file_holding_just_a_ref_passes_its_place_on_to_the_refs_file() -> None:
    refs = [file_ref("docs", "widgets/docs.yaml")]
    top, said, findings = read_top(
        {
            BASE: file_ref("acme", "acme.yaml"),
            ACME_FILE: realm("acme", widgets=refs),
            DOCS: widget("docs"),
        }
    )
    assert findings == []
    assert top is not None
    assert (top.node, top.file) == (ACME, ACME_FILE)  # the realm's entry file is the ref's
    assert said == [
        "read .treepos/base.yaml",
        "read .treepos/acme.yaml",
        "told acme",
        "read .treepos/widgets/docs.yaml",
    ]


def test_a_top_refs_policy_is_above_what_it_brings_in_which_is_told_all_the_same() -> None:
    top, said, findings = read_top(
        {BASE: wrap("around", child=file_ref("acme", "acme.yaml")), ACME_FILE: realm("acme")}
    )
    assert (findings, "told acme" in said) == ([], True)
    assert top is not None
    assert [w.placed.handle for w in top.wrapped_by] == ["around"]


def test_a_top_ref_bringing_in_a_kind_the_top_file_doesnt_hold_is_refused() -> None:
    top, _, findings = read_top({BASE: file_ref("acme", "acme.yaml"), ACME_FILE: widget("acme")})
    assert (top, [f.code for f in findings]) == (None, [Code.SCHEMA_INVALID])
    assert findings[0].params["problem"] == "this field holds realm, not widget"


def test_a_top_ref_whose_file_passes_its_place_on_again_tells_the_object_at_the_end() -> None:
    nested = BASE.beside("nested.yaml")
    top, said, findings = read_top(
        {
            BASE: file_ref("acme", "nested.yaml"),
            nested: wrap("around", child=file_ref("acme", "acme.yaml")),
            ACME_FILE: realm("acme", widgets=[file_ref("docs", "widgets/docs.yaml")]),
            DOCS: widget("docs"),
        }
    )
    assert findings == []
    assert top is not None
    assert said == [
        "read .treepos/base.yaml",
        "read .treepos/nested.yaml",
        "read .treepos/acme.yaml",
        "told acme",
        "read .treepos/widgets/docs.yaml",
    ]
