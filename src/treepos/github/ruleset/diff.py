"""A ruleset's diff: one not there is made; one there that isn't the one declared, compared as
`compare.py` says, is replaced whole, its bypass actors cleared and enforced; otherwise nothing."""

from treepos.github.ruleset.compare import same
from treepos.github.ruleset.model import Ruleset
from treepos.github.ruleset.operations import CreateRuleset, RulesetOperation, UpdateRuleset


def diff(desired: Ruleset, live: Ruleset | None) -> tuple[RulesetOperation, ...]:
    if live is None or live.id is None:
        return (CreateRuleset(desired.repo, desired.name, desired.include, desired.rules),)
    if same(desired, live):
        return ()
    return (UpdateRuleset(desired.repo, desired.name, live.id, desired.include, desired.rules),)
