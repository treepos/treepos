"""A ruleset operation's precondition, re-checked against the repo's rulesets before writing: a
ruleset is made where none has its name, and changed or deleted where the one its plan saw, by ID,
is still there."""

from collections.abc import Mapping

from treepos.github.ruleset.address import address
from treepos.github.ruleset.model import Ruleset
from treepos.github.ruleset.operations import CreateRuleset, RulesetOperation


def unmet(operation: RulesetOperation, live: Mapping[str, Ruleset]) -> str | None:
    """Why `operation` can't be written now, or none if it can; `live` is by address."""
    named = f"{operation.repo}'s ruleset {operation.name}"
    found = live.get(address(Ruleset(operation.repo, operation.name)))
    if isinstance(operation, CreateRuleset):
        return None if found is None else f"{named} is there already"
    if found is None or found.id != operation.id:
        return f"{named} isn't the one its plan saw, ID {operation.id}, now"
    return None
