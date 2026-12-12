"""`policy`: the rules everything in its child must keep, and the child it passes through.

A policy stands in place of any child, wherever an object of a kind goes, and passes it through:
its rules apply to the child and everything nested in it, and to nothing else. With no rules,
nothing below may write anything but its own handle. Each rule's handle is unique in the policy.
"""

from treepos.framework.holds import Held
from treepos.framework.named import Named
from treepos.framework.spec import Spec
from treepos.kinds.policy.rule import Rule


class PolicySpec(Spec):
    rules: Named[Rule] = ()
    child: Held  # the kind its position takes, or a list of them where it stands as a list entry
