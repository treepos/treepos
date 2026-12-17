"""`branch_rule`: what a repo's branches matching its patterns need, applied as a ruleset; an entry,
its key its name, compared exactly, as GitHub compares ruleset names."""

from treepos.framework.kind import Kind, Role
from treepos.kinds.branch_rule.spec import BranchRuleSpec


def _name(spec: BranchRuleSpec) -> str:
    return spec.github.name


BRANCH_RULE = Kind(name="branch_rule", role=Role.ENTRY, spec=BranchRuleSpec, key=_name)
