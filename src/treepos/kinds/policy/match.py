"""What a rule applies to: objects in the policy's child subtree, matched by kind, handle and
depth, each a value or a list of them, any of which may match.

A handle is matched by a name pattern. `exclude` is the shape of `match` with every field optional,
and takes its matches back out. Matching an entry by its key arrives with the first kind of entry.
"""

from typing import Annotated

from pydantic import Field

from treepos.framework.many import OneOrMany
from treepos.framework.spec import Spec
from treepos.kinds.policy.patterns.name import NamePatternText
from treepos.kinds.policy.patterns.segments import KindPatternText


class _Selecting(Spec):
    """The fields `match` and `exclude` share, but for `kind`, which only `match` requires."""

    handle: OneOrMany[NamePatternText] | None = None
    depth: Annotated[int, Field(ge=0)] | None = None  # nodes below the child; none, any depth


class Match(_Selecting):
    kind: OneOrMany[KindPatternText]


class Exclude(_Selecting):
    kind: OneOrMany[KindPatternText] | None = None
