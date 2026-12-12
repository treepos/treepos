"""Tree checks: rules on an object that need the whole tree, run once it's built."""

from collections.abc import Iterator
from typing import Annotated, Any

from tests.contracts.renderer import ENTRY
from tests.support.org import organization
from tests.support.trees import team
from tests.support.walk import built_ok

from treepos.adapters.memory_source import MemorySource
from treepos.adapters.renderer_none.renderer import NoneRenderer
from treepos.core.codes import Code
from treepos.core.files import Branch, FileAt
from treepos.core.paths import FieldPath, NodePath
from treepos.framework.built import Built
from treepos.framework.catalogue import Catalogue
from treepos.framework.holds import Held, Holds
from treepos.framework.kind import Kind, Role
from treepos.framework.many import Many
from treepos.framework.problem import Problem
from treepos.framework.spec import Spec
from treepos.framework.tree import TreeContext
from treepos.phases.compile.reading import Reading
from treepos.phases.compile.tree import check_tree, compile_tree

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
            spec=Realm,
            node=True,
        ),
        Kind(
            name="lamp",
            role=Role.OBJECT,
            spec=Lamp,
            tree_check=one_lit,
        ),
        Kind(
            name="shade",
            role=Role.PASS_THROUGH,
            spec=Shade,
            tree_check=always,
        ),
    ]
)


def compiled(text: str) -> tuple[Built | None, list[Any]]:
    reading = Reading(
        catalogue=CATALOGUE,
        source=MemorySource({TOP.repo: {TOP.revision: {TOP.path: text}}}),
        renderers={"renderer/none": NoneRenderer()},
        default_renderer="renderer/none",
    )
    outcome = compile_tree(TOP, reading, file_node=NodePath(("acme",)))
    return outcome.value, list(outcome.findings)


REALM = """kind: realm
handle: acme
spec:
  lamps:
    - {kind: lamp, handle: a, spec: {lit: true}}
    - {kind: lamp, handle: b, spec: {lit: %s}}
"""


def test_a_tree_check_finds_what_only_the_whole_tree_shows_where_it_was_written() -> None:
    _, findings = compiled(REALM % "true")
    assert [(f.code, str(f.at), f.file, f.line, f.node) for f in findings] == [
        (Code.SCHEMA_INVALID, "spec.lamps[0].spec.lit", TOP, 5, NodePath(("acme",))),
        (Code.SCHEMA_INVALID, "spec.lamps[1].spec.lit", TOP, 6, NodePath(("acme",))),
    ]


def test_a_tree_that_passes_its_checks_has_no_findings() -> None:
    top, findings = compiled(REALM % "false")
    assert (findings, top is not None) == ([], True)


SHADED = """kind: realm
handle: acme
spec:
  lamps:
    - kind: shade
      handle: s
      spec: {child: {kind: lamp, handle: a, spec: {}}}
"""


def test_a_pass_throughs_own_tree_check_runs_where_it_was_written() -> None:
    _, findings = compiled(SHADED)
    assert [(f.code, str(f.at), f.line) for f in findings] == [
        (Code.SCHEMA_INVALID, "spec.lamps[0].handle", 6)
    ]


def test_every_holder_holds_each_handle_of_a_kind_once_without_its_kind_asking() -> None:
    org = built_ok(organization(teams=[team("devs"), team("ops"), team("devs")]))
    repeats = [(f.code, str(f.at)) for f in check_tree(org) if f.code is Code.DUPLICATE_ENTRY]
    assert repeats == [(Code.DUPLICATE_ENTRY, "spec.teams[2].handle")]
