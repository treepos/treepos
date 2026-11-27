"""A segment pattern: a name split at a separator, with `*` only as a whole last segment.

A kind pattern splits at `/`, so `member_source/*` is every implementation of `member_source` and
`*` every kind; a version pattern splits at `.`, so `0.1.*` is every patch of 0.1. `*` stands for
one or more segments. One lies inside another when its segments start with the other's fixed
ones, as a prefix does.
"""

from dataclasses import dataclass
from typing import Annotated

from pydantic import AfterValidator


@dataclass(frozen=True)
class SegmentPattern:
    text: str
    fixed: tuple[str, ...]  # the segments before `*`, or all of them
    open: bool  # whether it ends in `*`
    separator: str

    def matches(self, value: str) -> bool:
        parts = tuple(value.split(self.separator))
        if not self.open:
            return parts == self.fixed
        return parts[: len(self.fixed)] == self.fixed and len(parts) > len(self.fixed)

    def inside(self, other: SegmentPattern) -> bool:
        """Whether everything this matches, `other` matches too."""
        if not other.open:
            return not self.open and self.fixed == other.fixed
        starts = self.fixed[: len(other.fixed)] == other.fixed
        return starts and (len(self.fixed) > len(other.fixed) or self.open)


def segment_pattern(text: str, separator: str, what: str) -> SegmentPattern:
    """`text` read as a pattern split at `separator`; a `ValueError` if it isn't one."""
    parts = tuple(text.split(separator))
    if any(not part for part in parts):
        raise ValueError(f"{text!r} isn't a {what}: an empty segment")
    if any("*" in part for part in parts[:-1]) or ("*" in parts[-1] and parts[-1] != "*"):
        raise ValueError(f"{text!r} isn't a {what}: * stands only as a whole last segment")
    if parts[-1] == "*":
        return SegmentPattern(text, parts[:-1], open=True, separator=separator)
    return SegmentPattern(text, parts, open=False, separator=separator)


def kind_pattern(text: str) -> SegmentPattern:
    return segment_pattern(text, "/", "kind pattern")


def version_pattern(text: str) -> SegmentPattern:
    return segment_pattern(text, ".", "version pattern")


def _kind(text: str) -> str:
    kind_pattern(text)
    return text


def _version(text: str) -> str:
    version_pattern(text)
    return text


type KindPatternText = Annotated[str, AfterValidator(_kind)]
type VersionPatternText = Annotated[str, AfterValidator(_version)]
