"""The rule that a handle names one object of its kind among those one holder holds, for a kind
GitHub's own records name by it, as a repo's marks do."""

from collections.abc import Iterator

from treepos.core.codes import Code
from treepos.core.paths import FieldPath
from treepos.framework.built import Built
from treepos.framework.problem import Problem


def handles_once(holder: Built, kind: str) -> Iterator[Problem]:
    """A problem with each object of `kind` that `holder` holds whose handle an earlier one has."""
    seen: set[str | None] = set()
    for child in holder.children:
        if child.built.placed.definition.name != kind:
            continue
        handle = child.built.placed.handle
        if handle in seen:
            problem = f"{kind} {handle} is declared twice here: give each a handle of its own"
            at = FieldPath(("spec",)) / child.at / FieldPath(("handle",))
            yield Problem(Code.DUPLICATE_ENTRY, {"problem": problem}, at)
        seen.add(handle)
