"""How a ruleset's operations sit in a plan, and what they're within.

A ruleset is written once its repo is where the plan wants it: made, renamed, restored from the
archive or made public. It's within its repo, which GitHub deletes it with, and an archived repo
keeps its rulesets; each branch ruleset of a managed repo that nobody declares is deleted
on its own, as granted by hand, each with a warning, as it takes away protection someone set, by
hand or by a declaration since dropped.
"""

from collections.abc import Sequence
from dataclasses import replace

from treepos.core.codes import Code
from treepos.framework.notice import Notice
from treepos.framework.object_type import Key
from treepos.framework.run import Run
from treepos.github.repository.address import at
from treepos.github.ruleset.model import Ruleset
from treepos.github.ruleset.operations import DeleteRuleset, RulesetOperation
from treepos.github.type_names import REPOSITORY


def needs(operation: RulesetOperation) -> tuple[Key, ...]:
    return ((REPOSITORY, at(operation.repo)),)


def within(ruleset: Ruleset) -> tuple[Key, ...]:
    return ((REPOSITORY, at(ruleset.repo)),)


def remove(live: Sequence[Ruleset], run: Run) -> tuple[DeleteRuleset, ...]:
    """Delete each branch ruleset nobody declares, by the ID it was read with, each expected as
    read."""
    return tuple(DeleteRuleset(replace(r, id=None), r.id) for r in live if r.id is not None)


def removing(operation: RulesetOperation) -> tuple[Notice, ...]:
    """A warning of each ruleset deleted, the only operation a removal is."""
    params = {"repo": operation.repo, "name": operation.name}
    return (Notice(Code.RULESET_UNDECLARED, params),)
