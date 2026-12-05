"""The runner's tree check: `top` is in the runner repo itself, in place or through a ref."""

import json
from collections.abc import Mapping

import pytest
from tests.support.org import organization
from tests.support.people import people
from tests.support.trees import team
from tests.support.walk import compiled

from treepos.core.codes import Code
from treepos.core.files import Branch, FileAt, Revision
from treepos.core.paths import NodePath
from treepos.framework.built import Built

RUNNER = FileAt("acme-runner", Branch("main"), ".treepos/runner.yaml")

ORG = json.dumps(organization(github={"members": ["will"]}, people=people(), teams=[team("devs")]))
INLINE = json.dumps(organization(github={"members": ["will"]}, people=people()))
RUNNER_TEXT = """kind: runner
handle: acme-runner
spec:
  tree: "812044"
  top: %s
"""

TO_ORG = "{kind: ref/file, handle: acme, spec: {file: org.yaml}}"
TO_REPO = (
    "{kind: ref/repo, handle: acme, spec: {repo: %s, path: %s,"
    " at: {kind: revision/branch, spec: {name: %s}}}}"
)


def compile_top(
    top: str, *, runner: str = RUNNER_TEXT, org: str = ORG
) -> tuple[Built | None, list[tuple[Code, str, NodePath]]]:
    repo = {RUNNER.path: runner % top, ".treepos/org.yaml": org}
    files: Mapping[str, Mapping[Revision, Mapping[str, str]]] = {
        RUNNER.repo: {RUNNER.revision: repo, Branch("dev"): repo},
        "elsewhere": {Branch("main"): {"org.yaml": ORG}},
    }
    outcome = compiled(files, RUNNER)
    return outcome.value, [(f.code, str(f.at), f.node) for f in outcome.findings]


ROOT = NodePath()


@pytest.mark.parametrize("top", [TO_ORG, INLINE], ids=["through a ref to a file", "in place"])
def test_top_is_the_trees_first_node_read_through_a_ref_to_a_file_in_the_runner_repo_or_in_place(
    top: str,
) -> None:
    tree, findings = compile_top(top)
    assert findings == []
    assert tree is not None
    [org] = tree.children
    assert (org.built.placed.definition.name, org.built.node) == (
        "organization",
        NodePath(("acme",)),
    )


def test_top_in_another_repo_is_refused() -> None:
    _, findings = compile_top(TO_REPO % ("elsewhere", "org.yaml", "main"))
    assert findings == [(Code.RUNNER_OBJECT_INVALID, "spec.top", ROOT)]


def test_top_at_another_revision_of_the_runner_repo_is_refused() -> None:
    _, findings = compile_top(TO_REPO % (RUNNER.repo, ".treepos/org.yaml", "dev"))
    assert findings == [(Code.RUNNER_OBJECT_INVALID, "spec.top", ROOT)]


def test_top_through_a_ref_naming_the_runner_repo_at_its_own_revision_is_its_file() -> None:
    _, findings = compile_top(TO_REPO % (RUNNER.repo, ".treepos/org.yaml", "main"))
    assert findings == []


def test_an_org_file_that_fails_holds_the_org_and_the_runner_adds_nothing() -> None:
    _, findings = compile_top(TO_ORG, org="kind: organization\nspec: [")
    assert [(code, node) for code, _, node in findings] == [
        (Code.RENDER_ERROR, NodePath(("acme",)))
    ]


def test_a_runner_file_that_fails_is_about_the_root_so_holds_everything() -> None:
    _, findings = compile_top(TO_ORG, runner="kind: runner\nspec: [%s")
    assert [(code, node) for code, _, node in findings] == [(Code.RENDER_ERROR, ROOT)]
