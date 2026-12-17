"""What one policy makes writable on an object, as research's step 1 says.

Every entry of every rule matching the object grants: `*` every field, a path that field and what's
under it, `[]` each element's; and for an entry, its holder's grant on the list it's in, every path
of it. Every `!` entry of a rule matching it takes its path out, whatever another rule grants: a
rule's `match` is its scope, and a `!` reaches nothing outside it. An entry in a list its holder may
not write isn't refused again: the holder's own refusal names the list. An entry in an entry is
opened through each holder in turn, and one inside a pass-through standing in its list, whose scope
the list is beyond, is taken as any object (`target.target_of`).
"""

from collections.abc import Iterator

from treepos.kinds.policy.evaluate.matches import matches
from treepos.kinds.policy.evaluate.target import Target
from treepos.kinds.policy.patterns.field_path import Concrete, FieldPathPattern, field_path
from treepos.kinds.policy.rule import DENIED
from treepos.kinds.policy.spec import PolicySpec


def writable(policy: PolicySpec, target: Target, path: Concrete) -> bool:
    entries = [e for rule in policy.rules if matches(rule, target) for e in rule.writable]
    if target.holder is not None:
        if not writable(policy, target.holder, target.held_in):
            return True  # the holder's refusal names its list
        granted = True
    else:
        granted = any(
            p.covers(path) for p in _paths(e for e in entries if not e.startswith(DENIED))
        )
    denied = _paths(e.removeprefix(DENIED) for e in entries if e.startswith(DENIED))
    return granted and not any(p.covers(path) for p in denied)


def _paths(entries: Iterator[str]) -> Iterator[FieldPathPattern]:
    return (field_path(e) for e in entries)
