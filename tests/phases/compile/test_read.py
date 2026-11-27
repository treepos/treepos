"""Reading one file into the tree: fetched, rendered, then walked."""

from treepos.adapters.memory_source import MemorySource
from treepos.adapters.renderer_none.renderer import NoneRenderer
from treepos.core.codes import Code
from treepos.core.files import Branch, FileAt
from treepos.core.findings import Finding
from treepos.core.paths import FieldPath, NodePath
from treepos.framework.built import Built
from treepos.framework.catalogue import Catalogue
from treepos.framework.kind import Kind, Role, Version
from treepos.framework.spec import Spec
from treepos.phases.compile.read import read_file
from treepos.phases.compile.reading import Reading

BASE = FileAt("org-tree", Branch("main"), ".treepos/base.yaml")
NODE = NodePath(("acme",))


class Widget(Spec):
    name: str
    size: int = 1


CATALOGUE = Catalogue.build(
    [
        Kind(
            name="widget",
            role=Role.OBJECT,
            model=Widget,
            versions=(Version(line="0.1", spec=Widget),),
        )
    ]
)


def read(files: dict[str, str]) -> tuple[Built | None, list[Finding]]:
    source = MemorySource({BASE.repo: {BASE.revision: files}})
    reading = Reading(
        catalogue=CATALOGUE, source=source, renderers={"renderer/none": NoneRenderer()}
    )
    outcome = read_file(BASE, reading, renderer="renderer/none", within=NodePath(), file_node=NODE)
    return outcome.value, list(outcome.findings)


WIDGET = "kind: widget\nversion: 0.1.0\nhandle: w\nspec:\n  name: w\n"


def test_a_file_is_read_rendered_and_walked_into_its_object() -> None:
    built, findings = read({BASE.path: WIDGET})
    assert findings == []
    assert built is not None
    assert built.placed.spec == Widget(name="w")


def test_a_finding_in_a_file_says_the_file_and_the_line_it_was_written_on() -> None:
    _, [finding] = read({BASE.path: WIDGET + "  size: big\n"})
    assert (finding.code, finding.at, finding.file, finding.line) == (
        Code.SCHEMA_INVALID,
        FieldPath(("spec", "size")),
        BASE,
        6,
    )
    assert finding.node == NODE


def test_a_field_left_out_is_found_on_its_parents_line() -> None:
    _, [finding] = read({BASE.path: "kind: widget\nversion: 0.1.0\nhandle: w\nspec:\n  size: 2\n"})
    assert (finding.at, finding.line) == (FieldPath(("spec", "name")), 4)


def test_a_file_that_cant_be_read_is_unreadable_holding_its_node() -> None:
    built, [finding] = read({})
    assert built is None
    assert (finding.code, finding.node, finding.file) == (Code.REF_UNREADABLE, NODE, BASE)
    assert finding.summary.startswith("org-tree@main:.treepos/base.yaml can't be read: ")


def test_a_file_breaking_a_strict_yaml_rule_is_not_strict_at_its_line() -> None:
    built, [finding] = read({BASE.path: WIDGET + "kind: widget\n"})
    assert built is None
    assert (finding.code, finding.file, finding.line) == (Code.YAML_NOT_STRICT, BASE, 6)
    assert finding.summary == "the key 'kind' appears twice"


def test_a_file_that_isnt_yaml_is_a_render_error_at_its_line() -> None:
    built, [finding] = read({BASE.path: "kind: [widget\nversion: 0.1.0\n"})
    assert built is None
    assert (finding.code, finding.file, finding.line) == (Code.RENDER_ERROR, BASE, 2)
