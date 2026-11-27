"""Tree checks: rules on an object that need the whole tree, run once it's built."""

from collections.abc import Iterator
from typing import Annotated, Any

from tests.contracts.renderer import ENTRY

from treepos.adapters.memory_source import MemorySource
from treepos.adapters.renderer_none.renderer import NoneRenderer
from treepos.core.codes import Code
from treepos.core.files import Branch, FileAt
from treepos.core.paths import FieldPath, NodePath
from treepos.framework.built import Built
from treepos.framework.catalogue import Catalogue
from treepos.framework.holds import Held, Holds
from treepos.framework.kind import Kind, Role, Version
from treepos.framework.many import Many
from treepos.framework.problem import Problem
from treepos.framework.spec import Spec
from treepos.framework.tree import TreeContext
from treepos.phases.compile.reading import Reading
from treepos.phases.compile.tree import compile_tree

TOP = FileAt("org-tree", Branch("main"), ENTRY)


class Realm(Spec):
    lamps: Annotated[Many[Held], Holds("lamp")] = ()


class Lamp(Spec):
    lit: bool = False


class Shade(Spec):
    child: Held


def always(shade: Built, ctx: TreeContext) -> Iterator[Problem]:
    """A pass-through's own rule: here, one that's always broken."""
    yield Problem(
        Code.SCHEMA_INVALID, {"problem": "a shade is never right"}, FieldPath(("handle",))
    )


def one_lit(lamp: Built, ctx: TreeContext) -> Iterator[Problem]:
    """A lamp is lit only if it's the only lit lamp in the tree."""
    lit = [other for other in ctx.of_kind("lamp") if other.placed.spec.lit]
    if lamp.placed.spec.lit and len(lit) > 1:
        yield Problem(
            Code.SCHEMA_INVALID, {"problem": "another lamp is lit"}, FieldPath(("spec", "lit"))
        )


CATALOGUE = Catalogue.build(
    [
        Kind(
            name="realm",
            role=Role.OBJECT,
            model=Realm,
            node=True,
            versions=(Version(line="0.1", spec=Realm, accepts={"lamps": {"lamp": ("0.1",)}}),),
        ),
        Kind(
            name="lamp",
            role=Role.OBJECT,
            model=Lamp,
            versions=(Version(line="0.1", spec=Lamp),),
            tree_check=one_lit,
        ),
        Kind(
            name="shade",
            role=Role.PASS_THROUGH,
            model=Shade,
            versions=(Version(line="0.1", spec=Shade),),
            tree_check=always,
        ),
    ]
)


def compiled(text: str) -> tuple[Built | None, list[Any]]:
    reading = Reading(
        catalogue=CATALOGUE,
        source=MemorySource({TOP.repo: {TOP.revision: {TOP.path: text}}}),
        renderers={"renderer/none": NoneRenderer()},
    )
    outcome = compile_tree(TOP, reading, file_node=NodePath(("acme",)))
    return outcome.value, list(outcome.findings)


REALM = """kind: realm
version: 0.1.0
handle: acme
spec:
  lamps:
    - {kind: lamp, version: 0.1.0, handle: a, spec: {lit: true}}
    - {kind: lamp, version: 0.1.0, handle: b, spec: {lit: %s}}
"""


def test_a_tree_check_finds_what_only_the_whole_tree_shows_where_it_was_written() -> None:
    _, findings = compiled(REALM % "true")
    assert [(f.code, str(f.at), f.file, f.line, f.node) for f in findings] == [
        (Code.SCHEMA_INVALID, "spec.lamps[0].spec.lit", TOP, 6, NodePath(("acme",))),
        (Code.SCHEMA_INVALID, "spec.lamps[1].spec.lit", TOP, 7, NodePath(("acme",))),
    ]


def test_a_tree_that_passes_its_checks_has_no_findings() -> None:
    top, findings = compiled(REALM % "false")
    assert (findings, top is not None) == ([], True)


SHADED = """kind: realm
version: 0.1.0
handle: acme
spec:
  lamps:
    - kind: shade
      version: 0.1.0
      handle: s
      spec: {child: {kind: lamp, version: 0.1.0, handle: a, spec: {}}}
"""


def test_a_pass_throughs_own_tree_check_runs_where_it_was_written() -> None:
    _, findings = compiled(SHADED)
    assert [(f.code, str(f.at), f.line) for f in findings] == [
        (Code.SCHEMA_INVALID, "spec.lamps[0].handle", 8)
    ]
