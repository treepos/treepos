"""A ruleset's diff: one not there is made; one there that isn't the one declared, compared as
`compare.py` says, is replaced whole; otherwise nothing."""

from dataclasses import replace

from treepos.github.ruleset.compare import same
from treepos.github.ruleset.model import Ruleset
from treepos.github.ruleset.operations import CreateRuleset, RulesetOperation, UpdateRuleset


def diff(desired: Ruleset, live: Ruleset | None) -> tuple[RulesetOperation, ...]:
    if live is None or live.id is None:
        return (CreateRuleset(desired),)
    if same(desired, live):
        return ()
    return (UpdateRuleset(desired, live.id, replace(live, id=None)),)
