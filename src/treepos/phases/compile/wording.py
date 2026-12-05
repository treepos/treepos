"""A schema problem in a config's words: what a field holds and what was written instead, where
pydantic's own wording would name a Python type ("Input should be a valid tuple"). A union says it
for itself (`treepos.framework.one_of`)."""

from pydantic_core import ErrorDetails

from treepos.framework.written import (
    LIST,
    MAPPING,
    NUMBER,
    TEXT,
    TRUE_OR_FALSE,
    WHOLE_NUMBER,
    written_as,
)

# What a field holds, by the error pydantic gives when it's written as something else.
_HOLDS = {
    "list_type": LIST,
    "tuple_type": LIST,
    "dict_type": MAPPING,
    "model_type": MAPPING,
    "string_type": TEXT,
    "int_type": WHOLE_NUMBER,
    "float_type": NUMBER,
    "bool_type": TRUE_OR_FALSE,
}
_SHOWN = 40  # the longest value a message repeats as written


def wording(problem: ErrorDetails) -> str | None:
    """`problem` in a config's words, or None where pydantic's, or a rule's own, already is."""
    kind, written = problem["type"], problem["input"]
    if kind == "missing":
        return "is required"
    if kind == "literal_error":
        expected = problem.get("ctx", {}).get("expected")
        return None if expected is None else _instead(str(expected), written, shown=True)
    holds = _HOLDS.get(kind)
    if holds is None or (written is not None and written_as(written) == holds):
        return None  # nothing to say, or written as what it holds, so another problem: pydantic's
    return _instead(holds, written, shown=False)


def _instead(holds: str, written: object, *, shown: bool) -> str:
    if written is None:
        return f"is {holds}, and is written empty"
    if shown and isinstance(written, str) and len(written) <= _SHOWN:
        return f"is {holds}, not {written!r}"
    return f"is {holds}, not {written_as(written)}"
