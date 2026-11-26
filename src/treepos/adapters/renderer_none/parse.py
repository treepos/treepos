"""Parsing text as strict YAML 1.2, the core schema, into one JSON value.

Read from ruamel's event stream, so what strict YAML forbids is refused before any value is
built: anchors and aliases, which allow exponential expansion; explicit tags, some of which build
objects; duplicate keys, which a lax parser silently resolves to the last; a key that isn't a
string; a directive; and anything but exactly one document. A `<<` key is an ordinary key, never
a merge, as YAML 1.2 says. A file over 1 MiB, or nested more than 64 levels deep, is refused
too, before it costs anything.
"""

from collections.abc import Iterator
from typing import Any

from ruamel.yaml import YAML
from ruamel.yaml.error import MarkedYAMLError, YAMLError
from ruamel.yaml.events import (
    AliasEvent,
    MappingEndEvent,
    MappingStartEvent,
    ScalarEvent,
    SequenceEndEvent,
    SequenceStartEvent,
    StreamEndEvent,
)
from ruamel.yaml.tokens import DirectiveToken

from treepos.adapters.renderer_none.scalars import NotJSON, resolve_plain
from treepos.core.json import JSON
from treepos.ports.renderer import Failure, Rendered, RenderFailure

MAX_BYTES = 1024 * 1024
MAX_DEPTH = 64


def parse(text: str, *, file: str) -> Rendered:
    """`text`'s one value, and the line of each value in it."""
    if len(text.encode()) > MAX_BYTES:
        raise RenderFailure(Failure.NOT_STRICT, "the file is over 1 MiB", file=file, line=None)
    parser = _Parser(file)
    yaml: Any = YAML(typ="rt", pure=True)  # ruamel has no type stubs, so its values are Any
    try:
        parser.no_directives(yaml.scan(text))
        return parser.document(iter(yaml.parse(text)))
    except MarkedYAMLError as error:
        marked: Any = error
        line = None if marked.problem_mark is None else int(marked.problem_mark.line) + 1
        message = str(marked.problem)
        raise RenderFailure(Failure.SYNTAX, message, file=file, line=line) from error
    except YAMLError as error:
        raise RenderFailure(Failure.SYNTAX, str(error), file=file, line=None) from error


class _Parser:
    def __init__(self, file: str) -> None:
        self.file = file
        self.lines: dict[str, int] = {}

    def no_directives(self, tokens: Iterator[Any]) -> None:
        for token in tokens:
            if _is(token, DirectiveToken):
                raise self.refused(token, "a directive such as %YAML isn't allowed")

    def document(self, events: Iterator[Any]) -> Rendered:
        next(events)  # the stream's start
        start = next(events)
        if _is(start, StreamEndEvent):
            raise self.refused(start, "the file holds no document")
        value = self.value(next(events), events, "", depth=0)
        next(events)  # the document's end
        if not _is(after := next(events), StreamEndEvent):
            raise self.refused(after, "the file holds more than one document")
        return Rendered(value, dict(self.lines), (self.file,))

    def value(
        self, event: Any, events: Iterator[Any], pointer: str, *, depth: int, line: int = 0
    ) -> JSON:
        """One value; `line` is its key's, where it has one, since that's where it's written."""
        if _is(event, AliasEvent):
            raise self.refused(event, "an alias isn't allowed: write the value out")
        if event.anchor is not None:
            raise self.refused(
                event, "an anchor isn't allowed: write the value out where it's used"
            )
        if event.tag is not None:
            raise self.refused(event, f"the tag {event.tag} isn't allowed")
        self.lines[pointer] = line or event.start_mark.line + 1
        if _is(event, ScalarEvent):
            return self.scalar(event)
        if depth == MAX_DEPTH:
            raise self.refused(event, f"values nest more than {MAX_DEPTH} levels deep")
        if _is(event, SequenceStartEvent):
            return self.sequence(events, pointer, depth + 1)
        if _is(event, MappingStartEvent):
            return self.mapping(events, pointer, depth + 1)
        raise self.refused(event, "unexpected YAML")

    def scalar(self, event: Any) -> JSON:
        if event.style is not None:  # quoted, or a block scalar
            return str(event.value)
        try:
            return resolve_plain(str(event.value))
        except NotJSON as error:
            raise self.refused(event, str(error)) from error

    def sequence(self, events: Iterator[Any], pointer: str, depth: int) -> list[JSON]:
        items: list[JSON] = []
        while not _is(event := next(events), SequenceEndEvent):
            items.append(self.value(event, events, f"{pointer}/{len(items)}", depth=depth))
        return items

    def mapping(self, events: Iterator[Any], pointer: str, depth: int) -> dict[str, JSON]:
        fields: dict[str, JSON] = {}
        while not _is(event := next(events), MappingEndEvent):
            key = self.key(event)
            if key in fields:
                raise self.refused(event, f"the key {key!r} appears twice")
            line = event.start_mark.line + 1
            here = f"{pointer}/{_escape(key)}"
            fields[key] = self.value(next(events), events, here, depth=depth, line=line)
        return fields

    def key(self, event: Any) -> str:
        if not _is(event, ScalarEvent):
            raise self.refused(event, "a key must be a plain string")
        if event.anchor is not None or event.tag is not None:
            raise self.refused(event, "a key can't carry an anchor or a tag")
        key = self.scalar(event)
        if not isinstance(key, str):
            raise self.refused(event, f"the key {event.value} isn't a string: quote it")
        return key

    def refused(self, event: Any, message: str) -> RenderFailure:
        line = event.start_mark.line + 1
        return RenderFailure(Failure.NOT_STRICT, message, file=self.file, line=line)


def _is(event: Any, kind: type) -> bool:
    """`isinstance` that leaves `event` as Any, since ruamel's event classes are untyped."""
    return isinstance(event, kind)


def _escape(key: str) -> str:
    """A key as a JSON Pointer token."""
    return key.replace("~", "~0").replace("/", "~1")
