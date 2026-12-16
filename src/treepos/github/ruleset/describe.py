"""A ruleset's operations as the plan format writes them: `create`, `update` and `delete` of a
`ruleset` in the org's repo, named by its name. A ruleset is made expecting none of that name, and
changed or deleted by the ID its plan saw, which its target names; a create or an update sets the
refs it covers and its rules, whole."""

from treepos.core.json import JSON
from treepos.framework.described import Described
from treepos.github.ruleset.model import Rules
from treepos.github.ruleset.operations import (
    CreateRuleset,
    DeleteRuleset,
    RulesetOperation,
    UpdateRuleset,
)
from treepos.github.type_names import RULESET as TYPE_NAME


def describe(operation: RulesetOperation, org: str) -> Described:
    target: dict[str, JSON] = {
        "kind": TYPE_NAME,
        "org": org,
        "repo": operation.repo,
        "name": operation.name,
    }
    match operation:
        case CreateRuleset(include=include, rules=rules):
            return Described("create", target, {"absent": True}, _changes(include, rules))
        case UpdateRuleset(id=ruleset_id, include=include, rules=rules):
            by_id = target | {"ruleset_id": ruleset_id}
            return Described("update", by_id, {}, _changes(include, rules))
        case DeleteRuleset(id=ruleset_id):
            return Described("delete", target | {"ruleset_id": ruleset_id}, {}, {})


def _changes(include: tuple[str, ...], rules: Rules) -> dict[str, JSON]:
    by_type: dict[str, JSON] = {kind: dict(parameters) for kind, parameters in rules.items()}
    return {"include": list(include), "rules": by_type}
