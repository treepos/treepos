"""The runner's tree check: `top` is in the runner repo itself, in place or through a ref."""

from treepos.adapters.memory_source import MemorySource
from treepos.adapters.renderer_none.renderer import NoneRenderer
from treepos.catalogue import CATALOGUE
from treepos.core.codes import Code
from treepos.core.files import Branch, FileAt
from treepos.core.paths import NodePath
from treepos.framework.built import Built
from treepos.phases.compile.reading import Reading
from treepos.phases.compile.tree import compile_tree

RUNNER = FileAt("acme-runner", Branch("main"), ".treepos/runner.yaml")

ORG = """kind: organization
version: 0.1.0
handle: acme
spec:
  github: {login: acme, owners: [will], members: [will]}
  break_glass: [will]
  people:
    kind: people
    version: 0.1.0
    handle: acme-people
    spec:
      accounts:
        - {kind: account, version: 0.1.0, handle: will, spec: {host: github.com, id: 1}}
  teams:
    - {kind: team, version: 0.1.0, handle: devs, spec: {github: {name: devs}}}
"""

RUNNER_TEXT = """kind: runner
version: 0.1.0
handle: acme-runner
spec:
  tree: "812044"
  top: %s
"""

TO_ORG = "{kind: ref/file, version: 0.1.0, handle: acme, spec: {file: org.yaml}}"
INLINE = (
    "{kind: organization, version: 0.1.0, handle: acme,"
    " spec: {github: {login: acme, owners: [will], members: [will]}, break_glass: [will],"
    " people: {kind: people, version: 0.1.0, handle: acme-people, spec: {accounts:"
    " [{kind: account, version: 0.1.0, handle: will, spec: {host: github.com, id: 1}}]}}}}"
)
TO_REPO = (
    "{kind: ref/repo, version: 0.1.0, handle: acme, spec: {repo: %s, path: %s,"
    " at: {kind: revision/branch, version: 0.1.0, spec: {name: %s}}}}"
)


def compiled(
    top: str, *, runner: str = RUNNER_TEXT, org: str = ORG
) -> tuple[Built | None, list[tuple[Code, str, NodePath]]]:
    repo = {RUNNER.path: runner % top, ".treepos/org.yaml": org}
    source = MemorySource(
        {
            RUNNER.repo: {RUNNER.revision: repo, Branch("dev"): repo},
            "elsewhere": {Branch("main"): {"org.yaml": ORG}},
        }
    )
    reading = Reading(CATALOGUE, source, {"renderer/none": NoneRenderer()})
    outcome = compile_tree(RUNNER, reading, file_node=NodePath())
    return outcome.value, [(f.code, str(f.at), f.node) for f in outcome.findings]


ROOT = NodePath()


def test_top_is_read_through_a_ref_to_a_file_in_the_runner_repo_and_is_the_trees_first_node() -> (
    None
):
    tree, findings = compiled(TO_ORG)
    assert findings == []
    assert tree is not None
    [org] = tree.children
    assert (org.built.placed.definition.name, org.built.node) == (
        "organization",
        NodePath(("acme",)),
    )


def test_top_written_in_place_in_the_runner_file_is_the_trees_first_node_too() -> None:
    tree, findings = compiled(INLINE)
    assert findings == []
    assert tree is not None
    [org] = tree.children
    assert (org.built.placed.definition.name, org.built.node) == (
        "organization",
        NodePath(("acme",)),
    )


def test_top_in_another_repo_is_refused() -> None:
    _, findings = compiled(TO_REPO % ("elsewhere", "org.yaml", "main"))
    assert findings == [(Code.RUNNER_OBJECT_INVALID, "spec.top", ROOT)]


def test_top_at_another_revision_of_the_runner_repo_is_refused() -> None:
    _, findings = compiled(TO_REPO % (RUNNER.repo, ".treepos/org.yaml", "dev"))
    assert findings == [(Code.RUNNER_OBJECT_INVALID, "spec.top", ROOT)]


def test_top_through_a_ref_naming_the_runner_repo_at_its_own_revision_is_its_file() -> None:
    _, findings = compiled(TO_REPO % (RUNNER.repo, ".treepos/org.yaml", "main"))
    assert findings == []


def test_an_org_file_that_fails_holds_the_org_and_the_runner_adds_nothing() -> None:
    _, findings = compiled(TO_ORG, org="kind: organization\nversion: [")
    assert [(code, node) for code, _, node in findings] == [
        (Code.RENDER_ERROR, NodePath(("acme",)))
    ]


def test_a_runner_file_that_fails_is_about_the_root_so_holds_everything() -> None:
    _, findings = compiled(TO_ORG, runner="kind: runner\nversion: [%s")
    assert [(code, node) for code, _, node in findings] == [(Code.RENDER_ERROR, ROOT)]
