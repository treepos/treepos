"""A ruleset's operations as the plan format writes them, all of the ruleset, and read back
exactly."""

import pytest

from treepos.core.json import JSON
from treepos.framework.described import Described
from treepos.github.ruleset.describe import describe
from treepos.github.ruleset.model import Ruleset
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
ADMIN: JSON = {"actor_id": 1, "actor_type": "OrganizationAdmin", "bypass_mode": "always"}
RULESET = Ruleset(
    "api",
    NAME,
    ("refs/heads/main",),
    RULES,
    (ADMIN,),
    "evaluate",
    exclude=("refs/heads/old",),
)
CHANGES: dict[str, JSON] = {
    "target": "branch",
    "include": ["refs/heads/main"],
    "exclude": ["refs/heads/old"],
    "enforcement": "evaluate",
    "bypass_actors": [ADMIN],
    "rules": {"pull_request": {"required_approving_review_count": 1}, "deletion": {}},
}
SEEN = Ruleset("api", NAME, ("refs/heads/main",), {"deletion": {}})  # as its plan read it
SEEN_CHANGES: dict[str, JSON] = {
    "target": "branch",
    "include": ["refs/heads/main"],
    "exclude": [],
    "enforcement": "active",
    "bypass_actors": [],
    "rules": {"deletion": {}},
}
EACH: dict[str, tuple[RulesetOperation, Described]] = {
    "create": (
        CreateRuleset(RULESET),
        Described("create", TARGET, {"absent": True}, CHANGES),
    ),
    "update": (
        UpdateRuleset(RULESET, 7, SEEN),
        Described("update", TARGET | {"ruleset_id": 7}, SEEN_CHANGES, CHANGES),
    ),
    "delete": (
        DeleteRuleset(SEEN, 7),
        Described("delete", TARGET | {"ruleset_id": 7}, SEEN_CHANGES, {}),
    ),
}


@pytest.mark.parametrize(("operation", "described"), EACH.values(), ids=EACH)
def test_each_is_written_naming_the_org_repo_and_ruleset_and_read_back_as_it_was(
    operation: RulesetOperation, described: Described
) -> None:
    assert describe(operation, "acme") == described
    assert read_back(described, "acme") == operation
