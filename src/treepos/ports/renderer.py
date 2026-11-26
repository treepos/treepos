"""The renderer port: a scope of files in, one JSON value out.

A renderer is the one place config is parsed, so the engine reads only JSON and never YAML. Every
renderer parses its result as strict YAML 1.2.
"""

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Protocol

from treepos.core.json import JSON


@dataclass(frozen=True)
class Scope:
    """What a render may read: its entry file, and the files beside it its renderer may load."""

    entry: str
    read: Callable[[str], str]
    """A path within the scope, to that file's text. Every read goes through it, and whatever it
    raises, such as a `SourceError`, a renderer lets through unchanged."""


@dataclass(frozen=True)
class Rendered:
    value: JSON
    lines: Mapping[str, int] = field(default_factory=dict[str, int])
    """The line of each value in the rendered text, keyed by its JSON Pointer."""
    files: tuple[str, ...] = ()  # every file the render read


class Failure(StrEnum):
    NOT_STRICT = "not_strict"  # valid YAML, but not strict YAML 1.2 as config must be
    SYNTAX = "syntax"  # not YAML at all


class RenderFailure(Exception):
    """Why a render produced no value, and where."""

    def __init__(self, failure: Failure, message: str, *, file: str, line: int | None) -> None:
        super().__init__(message)
        self.failure = failure
        self.message = message
        self.file = file
        self.line = line


class Renderer(Protocol):
    def render(self, scope: Scope) -> Rendered:
        """The scope's one value; a `RenderFailure` says why there's none."""
        ...
