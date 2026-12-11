"""Reading one file into the tree: fetched, rendered, then walked."""

from treepos.adapters.memory_source import MemorySource
from treepos.adapters.renderer_none.renderer import NoneRenderer
from treepos.core.codes import Code
from treepos.core.files import Branch, FileAt
from treepos.core.findings import Finding
from treepos.core.paths import FieldPath, NodePath
from treepos.framework.built import Built
from treepos.framework.catalogue import Catalogue
from treepos.framework.kind import Kind, Role
from treepos.framework.spec import Spec
from treepos.phases.compile.read import read_file
from treepos.phases.compile.reading import Reading
from treepos.ports.source import NoRepo, NotAFile, SourceError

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
            spec=Widget,
        )
    ]
)


class Refusing:
    """A source that refuses every file, saying `why`."""

    def __init__(self, why: SourceError) -> None:
        self.why = why

    def read(self, at: FileAt) -> str:
        raise self.why


def read(
    files: dict[str, str] | SourceError, *, in_tree_org: bool = False
) -> tuple[Built | None, list[Finding]]:
    if isinstance(files, SourceError):
        source = Refusing(files)
    else:
        source = MemorySource({BASE.repo: {BASE.revision: files}})
    reading = Reading(
        catalogue=CATALOGUE,
        source=source,
        renderers={"renderer/none": NoneRenderer()},
        default_renderer="renderer/none",
        in_tree_org=lambda repo: in_tree_org,
    )
    outcome = read_file(BASE, reading, renderer="renderer/none", within=NodePath(), file_node=NODE)
    return outcome.value, list(outcome.findings)


WIDGET = "kind: widget\nhandle: w\nspec:\n  name: w\n"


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
        5,
    )
    assert finding.node == NODE


def test_a_field_left_out_is_found_on_its_parents_line() -> None:
    _, [finding] = read({BASE.path: "kind: widget\nhandle: w\nspec:\n  size: 2\n"})
    assert (finding.at, finding.line) == (FieldPath(("spec", "name")), 3)


def test_a_file_that_cant_be_read_is_unreadable_holding_its_node() -> None:
    built, [finding] = read({})
    assert built is None
    assert (finding.code, finding.node, finding.file) == (Code.REF_UNREADABLE, NODE, BASE)
    assert finding.summary.startswith("org-tree@main:.treepos/base.yaml can't be read: ")


def test_a_file_breaking_a_strict_yaml_rule_is_not_strict_at_its_line() -> None:
    built, [finding] = read({BASE.path: WIDGET + "kind: widget\n"})
    assert built is None
    assert (finding.code, finding.file, finding.line) == (Code.YAML_NOT_STRICT, BASE, 5)
    assert finding.summary == "the key 'kind' appears twice"


def test_a_file_that_isnt_yaml_is_a_render_error_at_its_line() -> None:
    built, [finding] = read({BASE.path: "kind: [widget\n"})
    assert built is None
    assert (finding.code, finding.file, finding.line) == (Code.RENDER_ERROR, BASE, 2)


MISSING = NoRepo("repo acme/org-tree isn't there", repo="acme/org-tree")


def test_a_file_in_a_repo_the_tree_could_make_says_how_to_make_it_and_then_read_it() -> None:
    _, [finding] = read(MISSING, in_tree_org=True)
    assert (finding.code, finding.node, finding.file) == (Code.REF_REPO_MISSING, NODE, BASE)
    assert finding.summary == (
        "org-tree@main:.treepos/base.yaml can't be read: repo acme/org-tree isn't there. If this"
        " tree is to make the repo, first apply its entry without this ref, then add"
        " .treepos/base.yaml to the new repo, then put the ref back"
    )
    assert "path" not in finding.params  # the field path the result shows is left to it


def test_a_missing_repo_outside_the_trees_org_is_just_unreadable() -> None:
    _, [finding] = read(MISSING)
    assert finding.code is Code.REF_UNREADABLE


def test_a_path_that_isnt_a_file_says_a_ref_file_shares_one() -> None:
    _, [finding] = read(NotAFile("it's a folder"))
    assert (finding.code, finding.node, finding.file) == (Code.REF_NOT_A_FILE, NODE, BASE)
    assert finding.summary.endswith(
        "it's a folder. A ref reads one file: share a file with a ref/file"
    )
