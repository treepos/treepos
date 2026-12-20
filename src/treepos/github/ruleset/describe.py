"""A ruleset's operations as the plan format writes them: `create`, `update` and `delete` of a
`ruleset` in the org's repo, named by its name. A ruleset is made expecting none of that name, and
changed or deleted by the ID its plan saw, which its target names, expecting all of it as its plan
read it; a create or an update sets all of it, whole: what it targets, the refs it covers and
leaves out, its enforcement, its bypass actors and its rules."""

from treepos.core.json import JSON
from treepos.framework.described import Described
from treepos.github.ruleset.model import Ruleset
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
        case CreateRuleset(ruleset=ruleset):
            return Described("create", target, {"absent": True}, _changes(ruleset))
        case UpdateRuleset(ruleset=ruleset, id=ruleset_id, expect=expect):
            by_id = target | {"ruleset_id": ruleset_id}
            return Described("update", by_id, _changes(expect), _changes(ruleset))
        case DeleteRuleset(id=ruleset_id, expect=expect):
            by_id = target | {"ruleset_id": ruleset_id}
            return Described("delete", by_id, _changes(expect), {})


def _changes(ruleset: Ruleset) -> dict[str, JSON]:
    rules: dict[str, JSON] = {kind: dict(parameters) for kind, parameters in ruleset.rules.items()}
    return {
        "target": ruleset.target,
        "include": list(ruleset.include),
        "exclude": list(ruleset.exclude),
        "enforcement": ruleset.enforcement,
        "bypass_actors": list(ruleset.bypass),
        "rules": rules,
    }
