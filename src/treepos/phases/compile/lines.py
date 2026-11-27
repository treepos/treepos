"""Which line of a rendered file a field is on."""

from collections.abc import Mapping

from treepos.core.paths import FieldPath


def line_of(at: FieldPath, lines: Mapping[str, int]) -> int | None:
    """The line `at` was written on, or its nearest written parent's: a field left out has none."""
    here: FieldPath | None = at
    while here is not None:
        if (line := lines.get(here.pointer)) is not None:
            return line
        here = here.parent
    return None
