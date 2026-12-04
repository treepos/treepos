"""`revision/branch` 0.1: a branch, named never matched."""

import pytest
from pydantic import ValidationError

from treepos.core.files import Branch
from treepos.kinds.revision.branch.spec_0_1 import BranchSpec0_1


@pytest.mark.parametrize("name", ["main", "release/2026.11", "feat/m1-teams", "v1.x"])
def test_a_branch_revision_follows_that_branch(name: str) -> None:
    assert BranchSpec0_1.model_validate({"name": name}).revision() == Branch(name)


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
def test_a_name_git_check_ref_format_refuses_is_refused(name: str) -> None:
    with pytest.raises(ValidationError, match="isn't a branch name"):
        BranchSpec0_1.model_validate({"name": name})
