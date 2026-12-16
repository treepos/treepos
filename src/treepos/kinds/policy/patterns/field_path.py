"""A field path pattern: a path into an object's `spec`, split at `.`.

`github.name` covers that field, its whole value and everything under it; `github.*` covers only
what's under `github`; `*` covers every field. `[]` after a name steps into each element of a list,
so `github.access.collaborators[].id` is each element's `id`. A concrete path, a field's place in
a value, names a list's element by its index, which `[]` covers. There's no index or key in a
pattern: an entry's own fields are reached through rules on the entry's kind.

A form is allowed wherever it can be read without the kind's schema, so a path is checked by its
syntax alone: only a default refuses `*`, as which fields it would fill is the kind's to say.
"""

import re
from dataclasses import dataclass
from functools import partial
from typing import Annotated

from pydantic import AfterValidator

EACH = "[]"  # the segment standing for every element of a list
_NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")  # a spec's field, as config writes it: an identifier

type Concrete = tuple[str | int, ...]  # a field's place: names, and each list element's index


@dataclass(frozen=True)
class FieldPathPattern:
    text: str
    segments: tuple[str, ...]  # field names, and `[]` for every element
    open: bool  # `x.*`, or `*`: only what's under the segments

    def covers(self, path: Concrete) -> bool:
        """Whether the field at `path`, or what it's under, is one this names."""
        if len(path) < len(self.segments) or (self.open and len(path) == len(self.segments)):
            return False
        return all(_step(want, got) for want, got in zip(self.segments, path, strict=False))


def _step(want: str, got: str | int) -> bool:
    return type(got) is int if want == EACH else want == got  # an index, never a boolean


def field_path(text: str) -> FieldPathPattern:
    """`text` read as a field path pattern; a `ValueError` if it isn't one."""
    if text == "*":
        return FieldPathPattern(text, (), open=True)
    segments: list[str] = []
    parts = text.split(".")
    for index, part in enumerate(parts):
        if part == "*" and index == len(parts) - 1 and index > 0:
            return FieldPathPattern(text, tuple(segments), open=True)
        name, each = (part[:-2], True) if part.endswith(EACH) else (part, False)
        if not _NAME.fullmatch(name):
            raise ValueError(
                f"{text!r} isn't a field path: names split at ., each list's elements as [],"
                " and * only as the whole last part"
            )
        segments += [name, EACH] if each else [name]
    return FieldPathPattern(text, tuple(segments), open=False)


def names(path: Concrete) -> tuple[str, ...]:
    """A field's place as a pattern names it: each list element's index as `[]`."""
    return tuple(EACH if type(step) is int else str(step) for step in path)


def allowed(text: str, *, opened: bool) -> str:
    """`text`, if it's a field path, and names one field unless `opened`; a `ValueError` if not."""
    pattern = field_path(text)
    if pattern.open and not opened:
        raise ValueError(
            f"{text!r} names many fields, which a default can't fill: which fields there are is"
            " the kind's to say"
        )
    return text


type PathText = Annotated[str, AfterValidator(partial(allowed, opened=True))]
"""A path in any form: a check's, a `when`'s or a `distinct`'s, which reads one value, each
element's with `[]`, or each field's under it with `*`."""

type DefaultPathText = Annotated[str, AfterValidator(partial(allowed, opened=False))]
"""A default's path, which fills one value, or one in each element with `[]`."""
