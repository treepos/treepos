"""A policy and the refs below it: a ref it refuses is never fetched, and its rules reach refs in
the files a ref of its child brings in, at the depth of the node each is in."""

import json
from functools import partial
from typing import Annotated, Any

from tests.support.walk import written

from treepos.adapters.memory_source import MemorySource
from treepos.adapters.renderer_none.renderer import NoneRenderer
from treepos.core.codes import Code
from treepos.core.files import Branch, FileAt
from treepos.core.findings import Finding
from treepos.core.paths import NodePath
from treepos.framework.catalogue import Catalogue
from treepos.framework.holds import Held, Holds
from treepos.framework.kind import Kind, Role
from treepos.framework.many import Many
from treepos.framework.spec import Spec
from treepos.kinds.policy import POLICY
from treepos.kinds.ref import REF
from treepos.kinds.ref.file import REF_FILE
from treepos.kinds.renderer import RENDERER
from treepos.kinds.renderer.none import RENDERER_NONE
from treepos.phases.compile.read import read_file
from treepos.phases.compile.reading import Reading

BASE = FileAt("org-tree", Branch("main"), ".treepos/base.yaml")
DOCS = BASE.beside("widgets/docs.yaml")
SUB = BASE.beside("sub.yaml")


class Realm(Spec):
    realms: Annotated[Many[Held], Holds("realm")] = ()
    widgets: Annotated[Many[Held], Holds("widget")] = ()


class Widget(Spec):
    pass


CATALOGUE = Catalogue.build(
    [
        POLICY,
        REF,
        REF_FILE,
        RENDERER,
        RENDERER_NONE,
        Kind(name="realm", role=Role.OBJECT, spec=Realm, node=True),
        Kind(name="widget", role=Role.OBJECT, spec=Widget),
    ]
)
realm, widget, policy = (partial(written, kind) for kind in ("realm", "widget", "policy"))


def file_ref(handle: str, file: str) -> dict[str, Any]:
    return written("ref/file", handle, file=file)


def read(files: dict[FileAt, dict[str, Any]]) -> list[Finding]:
    """The findings of reading `BASE`, with `files` for the refs to read."""
    repos: dict[str, dict[Any, dict[str, str]]] = {}
    for at, content in files.items():
        repos.setdefault(at.repo, {}).setdefault(at.revision, {})[at.path] = json.dumps(content)
    reading = Reading(
        catalogue=CATALOGUE,
        source=MemorySource(repos),
        renderers={"renderer/none": NoneRenderer()},
    )
    outcome = read_file(
        BASE, reading, renderer="renderer/none", within=NodePath(), file_node=NodePath(("acme",))
    )
    return list(outcome.findings)


def refused(findings: list[Finding]) -> list[tuple[Code, FileAt | None, str]]:
    return [(f.code, f.file, str(f.at)) for f in findings]


DENY_REFS = {"handle": "no-refs", "match": {"kind": "ref/*"}, "deny": True}
VIOLATION = Code.POLICY_VIOLATION


def test_a_ref_a_rule_denies_is_refused_at_the_ref_and_never_fetched() -> None:
    wrapped = policy("p", rules=[DENY_REFS], child=file_ref("docs", "widgets/docs.yaml"))
    findings = read({BASE: realm("acme", widgets=[wrapped])})  # docs.yaml isn't there to fetch
    assert refused(findings) == [(VIOLATION, BASE, "spec.widgets[0].spec.child")]
    assert "no-refs" in findings[0].summary  # which rule refused it


def test_a_rules_checks_run_on_a_refs_own_fields_before_its_fetched() -> None:
    only_widgets = {
        "handle": "widget-files",
        "match": {"kind": "ref/file"},
        "validate": [{"path": "file", "glob": ["widgets/*"]}],
    }
    inside = policy("p", rules=[only_widgets], child=file_ref("docs", "widgets/docs.yaml"))
    assert read({BASE: realm("acme", widgets=[inside]), DOCS: widget("docs")}) == []
    outside = policy("p", rules=[only_widgets], child=file_ref("docs", "docs.yaml"))
    findings = read({BASE: realm("acme", widgets=[outside])})  # nor is docs.yaml there to fetch
    assert refused(findings) == [(VIOLATION, BASE, "spec.widgets[0].spec.child.spec.file")]


def test_a_rule_reaches_a_ref_in_a_file_the_refs_of_its_child_bring_in() -> None:
    inner_only = DENY_REFS | {"match": {"kind": "ref/*", "handle": "inner"}}
    wrapped = policy("p", rules=[inner_only], child=file_ref("sub", "sub.yaml"))
    findings = read(
        {
            BASE: realm("acme", realms=[wrapped]),
            SUB: realm("sub", widgets=[file_ref("inner", "widgets/docs.yaml")]),
        }
    )
    assert refused(findings) == [(VIOLATION, SUB, "spec.widgets[0]")]


def test_a_ref_written_in_the_node_a_policys_child_is_is_at_depth_0() -> None:
    at_the_child = DENY_REFS | {"match": {"kind": "ref/*", "handle": "inner", "depth": 0}}
    wrapped = policy("p", rules=[at_the_child], child=file_ref("sub", "sub.yaml"))
    findings = read(
        {
            BASE: realm("acme", realms=[wrapped]),
            SUB: realm("sub", widgets=[file_ref("inner", "widgets/docs.yaml")]),
        }
    )
    assert refused(findings) == [(VIOLATION, SUB, "spec.widgets[0]")]


def test_the_ref_a_policys_child_is_is_the_childs_own_at_depth_0() -> None:
    own = DENY_REFS | {"match": {"kind": "ref/*", "depth": 0}}
    wrapped = policy("p", rules=[own], child=file_ref("sub", "sub.yaml"))
    findings = read({BASE: realm("acme", realms=[wrapped])})
    assert refused(findings) == [(VIOLATION, BASE, "spec.realms[0].spec.child")]
