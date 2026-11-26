"""Parsing text as strict YAML 1.2 into one JSON value."""

import json

import pytest
from hypothesis import given
from hypothesis import strategies as st

from treepos.adapters.renderer_none.parse import MAX_BYTES, MAX_DEPTH, parse
from treepos.ports.renderer import Failure, RenderFailure

FILE = ".treepos/base.yaml"


def test_a_document_is_read_as_json_with_each_values_line() -> None:
    rendered = parse('kind: team\nspec:\n  members: [alice, "bob"]\n  privacy: no\n', file=FILE)
    assert rendered.value == {
        "kind": "team",
        "spec": {"members": ["alice", "bob"], "privacy": "no"},
    }
    assert rendered.lines == {
        "": 1,
        "/kind": 1,
        "/spec": 2,
        "/spec/members": 3,
        "/spec/members/0": 3,
        "/spec/members/1": 3,
        "/spec/privacy": 4,
    }
    assert rendered.files == (FILE,)


def test_a_values_line_is_its_keys_even_when_it_starts_below_or_is_empty() -> None:
    lines = parse("a:\nb:\n  c: 1\n", file=FILE).lines
    assert (lines["/a"], lines["/b"], lines["/b/c"]) == (1, 2, 3)


def test_quoted_and_block_scalars_are_strings() -> None:
    value = parse("a: '22'\nb: |\n  22\nc: >\n  true\n", file=FILE).value
    assert value == {"a": "22", "b": "22\n", "c": "true\n"}


def test_a_merge_key_is_an_ordinary_key() -> None:
    assert parse("<<: {a: 1}\n", file=FILE).value == {"<<": {"a": 1}}


def test_a_key_is_escaped_in_its_json_pointer() -> None:
    assert "/a~1b~0c" in parse("a/b~c: 1\n", file=FILE).lines


def test_values_may_nest_up_to_the_limit() -> None:
    assert parse("[" * MAX_DEPTH + "]" * MAX_DEPTH, file=FILE).value is not None


@pytest.mark.parametrize(
    ("text", "line", "problem"),
    [
        ("a: 1\na: 2\n", 2, "the key 'a' appears twice"),
        ("a: &x 1\n", 1, "an anchor isn't allowed"),
        ("a: [1, *x]\n", 1, "an alias isn't allowed"),
        ("a: !!str 1\n", 1, "the tag tag:yaml.org,2002:str isn't allowed"),
        ("a: !python/object x\n", 1, "isn't allowed"),
        ("22: x\n", 1, "the key 22 isn't a string: quote it"),
        ("? [a]\n: x\n", 1, "a key must be a plain string"),
        ("%YAML 1.1\n---\na: 1\n", 1, "a directive"),
        ("%FOO bar\n---\na: 1\n", 1, "a directive"),
        ("a: 1\n---\nb: 2\n", 2, "more than one document"),
        ("", 1, "holds no document"),
        ("a: .inf\n", 1, "JSON can't hold"),
        ("a: 1e999\n", 1, "too large a number"),
        ("a: " + "9" * 5000 + "\n", 1, "5000 digits is too long"),
        ("[" * (MAX_DEPTH + 1) + "]" * (MAX_DEPTH + 1), 1, "nest more than 64 levels"),
    ],
)
def test_what_strict_yaml_forbids_is_refused_with_its_line(
    text: str, line: int, problem: str
) -> None:
    with pytest.raises(RenderFailure) as caught:
        parse(text, file=FILE)
    assert (caught.value.failure, caught.value.file, caught.value.line) == (
        Failure.NOT_STRICT,
        FILE,
        line,
    )
    assert problem in caught.value.message


def test_a_file_over_the_size_limit_is_refused_before_it_is_parsed() -> None:
    with pytest.raises(RenderFailure, match="over 1 MiB") as caught:
        parse("a: 1\n" + "#" * MAX_BYTES, file=FILE)
    assert (caught.value.failure, caught.value.line) == (Failure.NOT_STRICT, None)


def test_text_that_isnt_yaml_is_a_syntax_failure() -> None:
    with pytest.raises(RenderFailure) as caught:
        parse("a: [1, 2\nb: 3\n", file=FILE)
    assert (caught.value.failure, caught.value.line) == (Failure.SYNTAX, 2)


# Any JSON text is YAML 1.2, so whatever JSON can hold must parse back unchanged: a property over
# every value Hypothesis can build, not a list of examples.
_TEXT = st.text(st.characters(blacklist_categories=("Cs", "Cc")), max_size=20)
_SCALARS = (
    st.none()
    | st.booleans()
    | st.integers(min_value=-(10**30), max_value=10**30)
    | st.floats(allow_nan=False, allow_infinity=False)
    | _TEXT
)
_VALUES = st.recursive(
    _SCALARS,
    lambda inner: st.lists(inner, max_size=4) | st.dictionaries(_TEXT, inner, max_size=4),
    max_leaves=20,
)


@given(_VALUES)
def test_any_json_value_written_as_json_parses_back_unchanged(value: object) -> None:
    parsed = parse(json.dumps(value, ensure_ascii=False), file=FILE).value
    # compared as JSON, since Python's `==` says `True == 1` and `1 == 1.0`
    assert json.dumps(parsed, sort_keys=True) == json.dumps(value, sort_keys=True)
