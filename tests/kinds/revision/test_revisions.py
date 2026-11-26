"""`revision/branch` and `revision/commit`: which version of a repo a ref reads."""

from typing import Any

import pytest

from treepos.catalogue import CATALOGUE
from treepos.core.files import Branch, Commit, Revision
from treepos.core.outcome import Outcome
from treepos.core.paths import NodePath
from treepos.framework.placed import Placed
from treepos.phases.compile.validate import validate

SHA = "3f9c2e1a4b5c6d7e8f9a0b1c2d3e4f5a6b7c8d9e"


def revision(kind: str, **spec: Any) -> Outcome[Placed[Any] | None]:
    document = {"kind": kind, "version": "0.1.0", "spec": spec}
    return validate(document, catalogue=CATALOGUE, node=NodePath())


@pytest.mark.parametrize(
    ("kind", "spec", "read"),
    [
        ("revision/branch", {"name": "main"}, Branch("main")),
        ("revision/branch", {"name": "release/2026.11"}, Branch("release/2026.11")),
        ("revision/commit", {"sha": SHA}, Commit(SHA)),
    ],
)
def test_a_revision_says_which_version_of_the_repo_is_read(
    kind: str, spec: dict[str, str], read: Revision
) -> None:
    outcome = revision(kind, **spec)
    assert outcome.findings == ()
    assert outcome.value is not None
    assert outcome.value.spec.revision() == read


@pytest.mark.parametrize(
    "name",
    [
        "",
        "release/*",
        "feat?",
        "a..b",
        "-x",
        "x.lock",
        "with space",
        "x/",
        "/x",
        "a//b",
        "@",
        "HEAD",
        "a@{1}",
        "feat/.x",
        "a.lock/b",
        "x.",
        "tab\there",
        "del\x7f",
    ],
)
def test_a_branch_is_named_never_matched_by_a_pattern(name: str) -> None:
    [finding] = revision("revision/branch", name=name).findings
    assert "isn't a branch name" in finding.summary


@pytest.mark.parametrize("sha", ["3f9c2e1", SHA.upper(), SHA + "0"])
def test_a_commit_is_its_full_sha(sha: str) -> None:
    [finding] = revision("revision/commit", sha=sha).findings
    assert "full 40-character commit SHA" in finding.summary
