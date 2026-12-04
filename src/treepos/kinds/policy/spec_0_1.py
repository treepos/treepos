"""`policy` 0.1: the rules everything in its child must keep, and the child it passes through.

A policy stands in place of any child, wherever an object of a kind goes, and passes it through:
its rules apply to the child and everything nested in it, and to nothing else. With no rules,
nothing below may write anything but its own handle. Each rule's handle is unique in the policy.
"""

from typing import Self

from pydantic import model_validator

from treepos.framework.holds import Held
from treepos.framework.many import Many
from treepos.framework.sets import written_twice
from treepos.framework.spec import Spec
from treepos.kinds.policy.rule import Rule


class PolicySpec0_1(Spec):
    rules: Many[Rule] = ()
    child: Held  # the kind its position takes, or a list of them where it stands as a list entry

    @model_validator(mode="after")
    def _rule_handles(self) -> Self:
        seen: set[str] = set()
        for rule in self.rules:
            if rule.handle in seen:
                raise written_twice(rule.handle, "a rule's handle is unique in its policy")
            seen.add(rule.handle)
        return self
