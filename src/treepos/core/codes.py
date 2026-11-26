"""The catalogue of finding codes: what each reports, its default severity and its effect.

A code's severity is a default the runner's `checks` may change later; its effect on the run is
fixed.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum


class Severity(StrEnum):
    ERROR = "error"
    WARNING = "warning"


class Effect(StrEnum):
    """What a finding at error level does to the run, fixed per code."""

    NODE = "node"  # holds the node it's about, and everything below it
    CHANGE = "change"  # keeps one change, and those that need it, from applying
    RUN = "run"  # stops the run before anything is applied
    REPORT = "report"  # only reported


@dataclass(frozen=True)
class CodeInfo:
    summary: str  # a template, filled from the finding's params
    severity: Severity
    effect: Effect


class Code(StrEnum):
    """Every finding code. A code is an interface: never renamed, never reused."""

    SCHEMA_INVALID = "schema_invalid"
    UNKNOWN_FIELD = "unknown_field"
    VERSION_NOT_ACCEPTED = "version_not_accepted"

    @property
    def info(self) -> CodeInfo:
        return _CATALOGUE[self]


_CATALOGUE: Mapping[Code, CodeInfo] = {
    Code.SCHEMA_INVALID: CodeInfo("{problem}", Severity.ERROR, Effect.NODE),
    Code.UNKNOWN_FIELD: CodeInfo("isn't a field of {kind} {line}", Severity.ERROR, Effect.NODE),
    Code.VERSION_NOT_ACCEPTED: CodeInfo(
        "{holder} {holder_line} accepts {kind} {accepted} here, not {written}",
        Severity.ERROR,
        Effect.NODE,
    ),
}
