"""What every renderer keeps: a scope in, one JSON value out, read as strict YAML 1.2."""

from collections.abc import Mapping

import pytest

from treepos.ports.renderer import Failure, Renderer, RenderFailure, Scope

ENTRY = ".treepos/base.yaml"


class Unreadable(Exception):
    """What this suite's scope raises for a file it doesn't hold."""


class Recorded:
    """A scope over some files that records every read, so a test sees what a render read."""

    def __init__(self, files: Mapping[str, str], entry: str = ENTRY) -> None:
        self.files = files
        self.reads: list[str] = []
        self.scope = Scope(entry=entry, read=self.read)

    def read(self, path: str) -> str:
        self.reads.append(path)
        if path not in self.files:
            raise Unreadable(path)
        return self.files[path]


class RendererContract:
    def make(self) -> Renderer:
        raise NotImplementedError

    def test_the_entry_file_renders_as_one_value_with_each_values_line(self) -> None:
        rendered = self.make().render(Recorded({ENTRY: "kind: team\nspec:\n  name: devs\n"}).scope)
        assert rendered.value == {"kind": "team", "spec": {"name": "devs"}}
        assert (rendered.lines["/kind"], rendered.lines["/spec/name"]) == (1, 3)

    def test_it_reads_only_through_its_scope_and_lists_each_file_it_read(self) -> None:
        scope = Recorded({ENTRY: "a: 1\n"})
        rendered = self.make().render(scope.scope)
        assert ENTRY in scope.reads
        assert set(rendered.files) == set(scope.reads)

    def test_its_result_is_strict_yaml_1_2(self) -> None:
        value = self.make().render(Recorded({ENTRY: "a: no\nb: 0755\n"}).scope).value
        assert value == {"a": "no", "b": 755}

    def test_a_result_breaking_a_strict_rule_is_not_strict_at_its_line(self) -> None:
        with pytest.raises(RenderFailure, match="appears twice") as caught:
            self.make().render(Recorded({ENTRY: "a: 1\na: 2\n"}).scope)
        assert (caught.value.failure, caught.value.file, caught.value.line) == (
            Failure.NOT_STRICT,
            ENTRY,
            2,
        )

    def test_a_result_that_isnt_yaml_is_a_syntax_failure(self) -> None:
        with pytest.raises(RenderFailure) as caught:
            self.make().render(Recorded({ENTRY: "a: [1\n"}).scope)
        assert caught.value.failure is Failure.SYNTAX

    def test_a_read_that_fails_is_let_through_unchanged(self) -> None:
        with pytest.raises(Unreadable, match=r"missing.yaml"):
            self.make().render(Recorded({}, entry="missing.yaml").scope)
