"""The rule that a handle names one object of its kind among those one holder holds, and a key one
entry: a list of named things is a mapping written as a list, so a handle or a key written twice is
an error. An entry's handle is a label, which may repeat; its key is compared as its kind compares
keys. It's judged once the holder's objects are built, refs read, since only then is each one's
handle or key known; the compile phase runs it for every holder."""

from collections.abc import Iterator

from treepos.core.codes import Code
from treepos.core.paths import FieldPath
from treepos.framework.built import Built
from treepos.framework.pass_through import CHILD
from treepos.framework.problem import Problem


def handles_once(holder: Built) -> Iterator[Problem]:
    """A problem with each object `holder` holds whose kind and handle an earlier one has, and each
    entry whose kind and key an earlier one has."""
    seen: set[tuple[str, str]] = set()
    for child in holder.children:
        placed = child.built.placed
        kind = placed.definition.kind
        if kind.key is not None:
            written = kind.key(placed.spec)
            name, problem = kind.compared(written), f"{kind.name} {written} is written twice here"
            inside = ("spec", CHILD) * len(child.built.wrapped_by)
            at = FieldPath(("spec",)) / child.at / FieldPath(inside)
        elif placed.handle is not None:
            name = placed.handle
            problem = f"{kind.name} {name} is declared twice here: give each a handle of its own"
            # its handle is where it's written: inside each pass-through around it, if any
            inside = ("spec", CHILD) * len(child.built.wrapped_by)
            at = FieldPath(("spec",)) / child.at / FieldPath((*inside, "handle"))
        else:
            continue
        if (kind.name, name) in seen:
            yield Problem(Code.DUPLICATE_ENTRY, {"problem": problem}, at)
        seen.add((kind.name, name))
