"""What a rule applies to: objects in the policy's child subtree, matched by kind, handle or key,
version and depth, each a value or a list of them, any of which may match.

A handle is matched by a name pattern, and never matches an entry, which has a key; a key is
matched exactly, since keys such as `release/*` are GitHub's own patterns. `exclude` is the shape
of `match` with every field optional, and takes its matches back out.
"""

from typing import Annotated

from pydantic import Field

from treepos.framework.many import OneOrMany
from treepos.framework.patterns.name import NamePatternText
from treepos.framework.patterns.segments import KindPatternText, VersionPatternText
from treepos.framework.spec import Spec

type Key = Annotated[str, Field(min_length=1)]  # an entry's key, exactly


class _Selecting(Spec):
    """The fields `match` and `exclude` share, but for `kind`, which only `match` requires."""

    handle: OneOrMany[NamePatternText] | None = None
    key: OneOrMany[Key] | None = None
    version: OneOrMany[VersionPatternText] | None = None
    depth: Annotated[int, Field(ge=0)] | None = None  # nodes below the child; none, any depth


class Match(_Selecting):
    kind: OneOrMany[KindPatternText]


class Exclude(_Selecting):
    kind: OneOrMany[KindPatternText] | None = None
