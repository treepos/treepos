"""A repo's operations as the plan format writes them: what, on which repo, expecting what."""

import pytest
from tests.support.repo_operations import CASES, IDS

from treepos.framework.described import Described
from treepos.github.repository.describe import describe
from treepos.github.repository.operations import RepoOperation


@pytest.mark.parametrize(("operation", "described"), CASES, ids=IDS)
def test_each_operation_is_written_as_the_plan_format_says(
    operation: RepoOperation, described: Described
) -> None:
    assert describe(operation, "acme") == described
