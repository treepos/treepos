"""A ruleset's operations as the plan format writes them, and read back exactly."""

import pytest

from treepos.core.json import JSON
from treepos.framework.described import Described
from treepos.github.ruleset.describe import describe
from treepos.github.ruleset.operations import (
    CreateRuleset,
    DeleteRuleset,
    RulesetOperation,
    UpdateRuleset,
)
from treepos.github.ruleset.read_back import read_back

NAME = "treepos branch: main"
TARGET = {"kind": "ruleset", "org": "acme", "repo": "api", "name": NAME}
RULES: dict[str, dict[str, JSON]] = {
    "pull_request": {"required_approving_review_count": 1},
    "deletion": {},
}
CHANGES: dict[str, JSON] = {
    "include": ["refs/heads/main"],
    "rules": {"pull_request": {"required_approving_review_count": 1}, "deletion": {}},
}
EACH: dict[str, tuple[RulesetOperation, Described]] = {
    "create": (
        CreateRuleset("api", NAME, ("refs/heads/main",), RULES),
        Described("create", TARGET, {"absent": True}, CHANGES),
    ),
    "update": (
        UpdateRuleset("api", NAME, 7, ("refs/heads/main",), RULES),
        Described("update", TARGET | {"ruleset_id": 7}, {}, CHANGES),
    ),
    "delete": (
        DeleteRuleset("api", NAME, 7),
        Described("delete", TARGET | {"ruleset_id": 7}, {}, {}),
    ),
}


@pytest.mark.parametrize(("operation", "described"), EACH.values(), ids=EACH)
def test_each_is_written_naming_the_org_repo_and_ruleset_and_read_back_as_it_was(
    operation: RulesetOperation, described: Described
) -> None:
    assert describe(operation, "acme") == described
    assert read_back(described, "acme") == operation
