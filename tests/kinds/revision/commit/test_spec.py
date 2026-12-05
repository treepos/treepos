"""`revision/commit`: one commit, by its full SHA."""

import pytest
from pydantic import ValidationError
from tests.support.github_data import SHA

from treepos.core.files import Commit
from treepos.kinds.revision.commit.spec import CommitSpec


def test_a_commit_reads_exactly_that_commit() -> None:
    assert CommitSpec.model_validate({"sha": SHA}).revision() == Commit(SHA)


@pytest.mark.parametrize(
    "sha", ["3f9c2e1", SHA.upper(), SHA + "0", ""], ids=["short", "upper", "long", "empty"]
)
def test_anything_but_a_full_lowercase_sha_is_refused(sha: str) -> None:
    with pytest.raises(ValidationError, match="full 40-character commit SHA"):
        CommitSpec.model_validate({"sha": sha})
