"""`branch_rule`: what a repo's branches matching a pattern need, applied as a ruleset; an entry,
its key its pattern, compared exactly, as GitHub compares branch patterns."""

from treepos.framework.kind import Kind, Role
from treepos.kinds.branch_rule.spec import BranchRuleSpec


def _pattern(spec: BranchRuleSpec) -> str:
    return spec.github.pattern


BRANCH_RULE = Kind(name="branch_rule", role=Role.ENTRY, spec=BranchRuleSpec, key=_pattern)
