"""A ruleset's operation read back from the plan format, exactly as `describe` writes it.
Whatever else is written, or another org named, is a `PlanError`, so apply never runs an operation
it can't account for."""

from collections.abc import Mapping

from treepos.core.json import JSON
from treepos.framework.described import Described
from treepos.framework.plan_error import PlanError
from treepos.github.ruleset.model import Rules
from treepos.github.ruleset.operations import (
    CreateRuleset,
    DeleteRuleset,
    RulesetOperation,
    UpdateRuleset,
)
from treepos.github.type_names import RULESET as TYPE_NAME

NAMED = {"kind", "org", "repo", "name"}


def read_back(described: Described, org: str) -> RulesetOperation:
    target = described.target
    match described.op:
        case "create":
            repo, name = _target(target, org, NAMED)
            if dict(described.preconditions) != {"absent": True}:
                raise PlanError("making a ruleset expects none of its name")
            include, rules = _changes(described.changes)
            return CreateRuleset(repo, name, include, rules)
        case "update":
            repo, name = _target(target, org, {*NAMED, "ruleset_id"})
            _expects_nothing(described)
            include, rules = _changes(described.changes)
            return UpdateRuleset(repo, name, _id(target), include, rules)
        case "delete":
            repo, name = _target(target, org, {*NAMED, "ruleset_id"})
            _expects_nothing(described)
            if described.changes:
                raise PlanError("deleting a ruleset changes nothing")
            return DeleteRuleset(repo, name, _id(target))
        case op:
            raise PlanError(f"{op} isn't an operation on a ruleset")


def _target(target: Mapping[str, JSON], org: str, fields: set[str]) -> tuple[str, str]:
    if target.get("kind") != TYPE_NAME:
        raise PlanError(f"a ruleset's operation targets a {target.get('kind')}, not a ruleset")
    if set(target) != fields:
        raise PlanError(f"a ruleset's operation targets its {', '.join(sorted(fields))}")
    if target["org"] != org:
        raise PlanError(f"a ruleset's operation names the org {target['org']}, not {org}")
    repo, name = target["repo"], target["name"]
    if not isinstance(repo, str) or not repo or not isinstance(name, str) or not name:
        raise PlanError("a ruleset's operation names its repo and itself")
    return repo, name


def _expects_nothing(described: Described) -> None:
    if described.preconditions:
        raise PlanError("a change to a ruleset expects only the one its target names, by ID")


def _id(target: Mapping[str, JSON]) -> int:
    ruleset_id = target["ruleset_id"]
    if isinstance(ruleset_id, bool) or not isinstance(ruleset_id, int) or ruleset_id < 1:
        raise PlanError("a ruleset's ID is a number")
    return ruleset_id


def _changes(changes: Mapping[str, JSON]) -> tuple[tuple[str, ...], Rules]:
    include, rules = changes.get("include"), changes.get("rules")
    if set(changes) != {"include", "rules"}:
        raise PlanError("a ruleset's write sets the refs it covers and its rules")
    if not isinstance(include, list) or not all(isinstance(i, str) for i in include):
        raise PlanError("a ruleset covers a list of refs")
    if not isinstance(rules, dict) or not all(isinstance(p, dict) for p in rules.values()):
        raise PlanError("a ruleset's rules are each a type and its parameters")
    return tuple(str(i) for i in include), {
        k: dict(p) for k, p in rules.items() if isinstance(p, dict)
    }
