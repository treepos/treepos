"""The rule that a handle names one object of its kind among those one holder holds: a list of
named things is a mapping written as a list, so a handle written twice is an error, as a key
written twice is. It's judged once the holder's objects are built, refs read, since only then is
each one's handle known; the compile phase runs it for every holder."""

from collections.abc import Iterator

from treepos.core.codes import Code
from treepos.core.paths import FieldPath
from treepos.framework.built import Built
from treepos.framework.pass_through import CHILD
from treepos.framework.problem import Problem


def handles_once(holder: Built) -> Iterator[Problem]:
    """A problem with each object `holder` holds whose kind and handle an earlier one has."""
    seen: set[tuple[str, str]] = set()
    for child in holder.children:
        kind, handle = child.built.placed.definition.name, child.built.placed.handle
        if handle is None:
            continue
        if (kind, handle) in seen:
            problem = f"{kind} {handle} is declared twice here: give each a handle of its own"
            # its handle is where it's written: inside each pass-through around it, if any
            inside = ("spec", CHILD) * len(child.built.wrapped_by)
            at = FieldPath(("spec",)) / child.at / FieldPath((*inside, "handle"))
            yield Problem(Code.DUPLICATE_ENTRY, {"problem": problem}, at)
        seen.add((kind, handle))
