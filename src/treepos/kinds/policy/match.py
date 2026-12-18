"""What a rule applies to: objects in the policy's child subtree, matched by kind, handle and
depth, each a value or a list of them, any of which may match, and by its values: every condition
of `when` holds on it, read as `evaluate/matches.py` says.

A handle is matched by a name pattern. `exclude` is the shape of `match` with every field optional,
and takes its matches back out. An entry is matched by its key, compared as its kind compares
keys, and never by its handle, a label; `key` never matches an object.
"""

from typing import Annotated

from pydantic import Field

from treepos.framework.many import Many
from treepos.framework.sets import OneOrSet
from treepos.framework.spec import Spec
from treepos.kinds.policy.check import Condition
from treepos.kinds.policy.patterns.name import NamePatternText
from treepos.kinds.policy.patterns.segments import KindPatternText


class _Selecting(Spec):
    """The fields `match` and `exclude` share, but for `kind`, which only `match` requires."""

    handle: OneOrSet[NamePatternText] | None = None
    key: OneOrSet[str] | None = None  # an entry's, exactly: no pattern, as keys are GitHub's
    depth: Annotated[int, Field(ge=0)] | None = None  # nodes below the child; none, any depth
    when: Many[Condition] = ()  # each must hold on the object


class Match(_Selecting):
    kind: OneOrSet[KindPatternText]


class Exclude(_Selecting):
    kind: OneOrSet[KindPatternText] | None = None
