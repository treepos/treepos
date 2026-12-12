"""A list in config of named things written in place, each with a `handle` of its own, held as a
tuple: a mapping written as a list, so a handle written twice is an error, as a key written twice
is. Its entries are never refs, so it's judged as the field is read; named things a holder holds,
whose handles are known only once they're built, are `handles_once`'s."""

from typing import Annotated, Any

from pydantic import AfterValidator, BeforeValidator

from treepos.framework.many import as_tuple
from treepos.framework.sets import written_twice


def _handles_once(entries: tuple[Any, ...]) -> tuple[Any, ...]:
    seen: set[object] = set()
    for entry in entries:
        handle: object = entry.handle
        if handle in seen:
            raise written_twice(handle, "a handle names one entry of its list")
        seen.add(handle)
    return entries


type Named[T] = Annotated[tuple[T, ...], BeforeValidator(as_tuple), AfterValidator(_handles_once)]
"""A list in config of named things written in place, each with its own `handle`, which every
entry's model must have."""
