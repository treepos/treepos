"""`ref/file` and `ref/repo`: where each points."""

from typing import Any

import pytest

from treepos.catalogue import CATALOGUE
from treepos.core.files import Branch, Commit, FileAt
from treepos.core.paths import NodePath
from treepos.framework.built import Built
from treepos.framework.parts import LocateError
from treepos.phases.compile.walk import build

WITHIN = FileAt("org-tree", Branch("main"), ".treepos/base.yaml")
SHA = "3f9c2e1a4b5c6d7e8f9a0b1c2d3e4f5a6b7c8d9e"
MAIN = {"kind": "revision/branch", "version": "0.1.0", "spec": {"name": "main"}}


def ref(kind: str, **spec: Any) -> dict[str, Any]:
    return {"kind": kind, "version": "0.1.0", "handle": "docs", "spec": spec}


def built(document: dict[str, Any]) -> tuple[Built | None, list[str]]:
    outcome = build(document, catalogue=CATALOGUE, within=NodePath(), file_node=NodePath())
    return outcome.value, [f"{f.at}: {f.summary}" for f in outcome.findings]


def locate(ref_: Built) -> FileAt:
    part = ref_.placed.definition.kind.locate
    assert part is not None
    return part(ref_, WITHIN)


def located(document: dict[str, Any]) -> FileAt:
    ref_, findings = built(document)
    assert findings == []
    assert ref_ is not None
    return locate(ref_)


def test_a_file_ref_points_beside_the_file_its_written_in() -> None:
    at = located(ref("ref/file", file="./repos/docs.yaml"))
    assert at == FileAt("org-tree", Branch("main"), ".treepos/repos/docs.yaml")


def test_a_repo_ref_points_at_its_path_in_its_repo_at_its_revision() -> None:
    pinned = {"kind": "revision/commit", "version": "0.1.0", "spec": {"sha": SHA}}
    at = located(ref("ref/repo", repo="platform-config", path="repos/web.yaml", at=pinned))
    assert at == FileAt("platform-config", Commit(SHA), "repos/web.yaml")


def test_a_repo_ref_may_name_another_owners_repo() -> None:
    at = located(ref("ref/repo", repo="other-org/config", path="a.yaml", at=MAIN))
    assert at.repo == "other-org/config"


def test_a_file_ref_out_of_its_repo_points_nowhere() -> None:
    ref_, _ = built(ref("ref/file", file="../../x.yaml"))
    assert ref_ is not None
    with pytest.raises(LocateError, match="leaves the repo"):
        locate(ref_)


def test_a_repo_ref_whose_revision_isnt_valid_points_nowhere() -> None:
    bad = {"kind": "revision/commit", "version": "0.1.0", "spec": {"sha": "abc"}}
    ref_, findings = built(ref("ref/repo", repo="web", path="a.yaml", at=bad))
    assert [f.split(":")[0] for f in findings] == ["spec.at.spec.sha"]
    assert ref_ is not None
    with pytest.raises(LocateError, match="revision isn't valid"):
        locate(ref_)


def test_a_ref_may_name_its_renderer() -> None:
    renderer: dict[str, Any] = {"kind": "renderer/none", "version": "0.1.0", "spec": {}}
    ref_, findings = built(ref("ref/file", file="docs.yaml", renderer=renderer))
    assert findings == []
    assert ref_ is not None
    assert [c.built.placed.definition.name for c in ref_.children] == ["renderer/none"]


@pytest.mark.parametrize(
    ("document", "at", "problem"),
    [
        (ref("ref/file", file="/etc/x.yaml"), "spec.file", "must be a relative path"),
        (ref("ref/repo", repo="a b", path="x.yaml", at=MAIN), "spec.repo", "isn't a repo name"),
        (ref("ref/repo", repo="acme/..", path="x.yaml", at=MAIN), "spec.repo", "isn't a repo"),
        (ref("ref/repo", repo="web.git", path="x.yaml", at=MAIN), "spec.repo", "isn't a repo"),
        (ref("ref/repo", repo="a" * 101, path="x.yaml", at=MAIN), "spec.repo", "isn't a repo"),
        (ref("ref/file", file="."), "spec.file", "names a folder"),
        (ref("ref/file", file="repos/"), "spec.file", "names a folder"),
        (ref("ref/repo", repo="web", path="../x.yaml", at=MAIN), "spec.path", "leaves the repo"),
    ],
)
def test_a_ref_written_wrongly_is_refused(document: dict[str, Any], at: str, problem: str) -> None:
    _, findings = built(document)
    [finding] = findings
    assert finding.startswith(f"{at}: ")
    assert problem in finding
