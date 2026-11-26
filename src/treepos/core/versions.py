"""Schema versions: what a file declares, and the lines a kind reads.

Every object declares its kind's version as a `MAJOR.MINOR.PATCH` string. A kind defines one
line per `MAJOR.MINOR`, each with its own fields and defaults, so a file is read by exactly the
line it names, whatever its PATCH.
"""

import re
from collections.abc import Iterable
from dataclasses import dataclass

_NUMBER = r"(0|[1-9][0-9]*)"
_SEMVER = re.compile(rf"{_NUMBER}\.{_NUMBER}\.{_NUMBER}")
_LINE = re.compile(rf"{_NUMBER}\.{_NUMBER}")


class VersionError(ValueError):
    """A version that's malformed, or one no line reads. The message says which."""


@dataclass(frozen=True, order=True)
class Line:
    """A `MAJOR.MINOR` of a kind's schema: the fields and defaults of every `PATCH` in it."""

    major: int
    minor: int

    @classmethod
    def parse(cls, text: str) -> Line:
        match = _LINE.fullmatch(text)
        if match is None:
            raise VersionError(f"a version line must be MAJOR.MINOR, such as 0.1, not {text!r}")
        return cls(int(match[1]), int(match[2]))

    def __str__(self) -> str:
        return f"{self.major}.{self.minor}"


@dataclass(frozen=True)
class SemVer:
    """The version an object declares."""

    major: int
    minor: int
    patch: int

    @classmethod
    def parse(cls, value: object) -> SemVer:
        """A declared version. YAML reads `1.0` as a number, so a number is refused too."""
        match = _SEMVER.fullmatch(value) if isinstance(value, str) else None
        if match is None:
            raise VersionError(f"version must be MAJOR.MINOR.PATCH, such as 0.1.0, not {value!r}")
        return cls(int(match[1]), int(match[2]), int(match[3]))

    @property
    def line(self) -> Line:
        return Line(self.major, self.minor)

    def __str__(self) -> str:
        return f"{self.major}.{self.minor}.{self.patch}"


def accepted(line: Line, lines: Iterable[Line]) -> bool:
    """Whether a holder listing `lines` accepts a held object at `line`.

    Each `0.MINOR` may break, so it's accepted only when listed; after 1.0, a listed line accepts
    the rest of its MAJOR.
    """
    return any(
        line.major == listed.major
        and (line.minor == listed.minor if listed.major == 0 else line.minor >= listed.minor)
        for listed in lines
    )


def line_for(version: SemVer, lines: Iterable[Line]) -> Line:
    """The line that reads `version`, or why none does."""
    known = sorted(set(lines))
    if version.line in known:
        return version.line
    if not known or version.line > known[-1]:
        raise VersionError(f"this file needs schema {version.line}, newer than this engine reads")
    readable = ", ".join(str(line) for line in known)
    raise VersionError(f"schema {version.line} isn't one this engine reads; it reads {readable}")
