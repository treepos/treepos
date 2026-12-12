"""`revision/branch`: a branch, named never matched."""

import pytest

from treepos.core.files import Branch
from treepos.kinds.revision.branch.spec import BranchSpec


@pytest.mark.parametrize("name", ["main", "release/2026.11", "feat/m1-teams", "v1.x", "a..b"])
def test_a_branch_revision_follows_the_branch_it_names_as_written(name: str) -> None:
    assert BranchSpec.model_validate({"name": name}).revision() == Branch(name)
