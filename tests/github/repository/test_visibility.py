"""Which visibility GitHub lets an org's repo have."""

import pytest

from treepos.github.repository.model import Visibility
from treepos.github.repository.visibility import refused


@pytest.mark.parametrize("visibility", ["private", "public"])
def test_a_private_or_public_repo_is_any_orgs(visibility: Visibility) -> None:
    assert refused(visibility, in_enterprise=False) is None


def test_an_internal_repo_is_only_an_enterprises_orgs() -> None:
    assert refused("internal", in_enterprise=True) is None
    assert refused("internal", in_enterprise=False) == (
        "internal visibility is only for an enterprise's orgs, and this org is in none"
    )
