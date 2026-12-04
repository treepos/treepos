"""`revision/commit` 0.1: one commit, by its full SHA."""

import pytest
from pydantic import TypeAdapter, ValidationError
from tests.support.json_schema import schema_takes

from treepos.core.files import Commit
from treepos.kinds.revision.commit.spec import CommitSpec, Sha

SHA = "3f9c2e1a4b5c6d7e8f9a0b1c2d3e4f5a6b7c8d9e"
SHAS = TypeAdapter[str](Sha)


def test_a_commit_reads_exactly_that_commit() -> None:
    assert CommitSpec.model_validate({"sha": SHA}).revision() == Commit(SHA)
    assert schema_takes(SHAS, SHA)


@pytest.mark.parametrize(
    "sha", ["3f9c2e1", SHA.upper(), SHA + "0", ""], ids=["short", "upper", "long", "empty"]
)
def test_anything_but_a_full_lowercase_sha_is_refused(sha: str) -> None:
    with pytest.raises(ValidationError, match="full 40-character commit SHA"):
        CommitSpec.model_validate({"sha": sha})
    assert not schema_takes(SHAS, sha)
