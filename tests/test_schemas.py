"""The schema files in `schemas/`, held to the rules in docs/contributing/testing.md#schemas: each
what the generator writes, a released line's never changing what it accepts, a growing schema only
gaining alternatives, and every config file in the test cases matching its schema."""

import json
import posixpath
import re
from pathlib import Path
from typing import Any, cast

import pytest
from jsonschema import Draft202012Validator
from referencing import Registry
from referencing.jsonschema import DRAFT202012

from treepos.adapters.renderer_none.parse import parse
from treepos.catalogue import CATALOGUE
from treepos.core.versions import Line, SemVer
from treepos.framework.kind import Role
from treepos.framework.schemas import RESOLVED, VALUES, generate

ROOT = Path(__file__).parent.parent / "schemas"
RELEASED = ROOT / "released.txt"
# Where the files are read from, as an editor reads them from a URL: a schema names no home, so
# its relative links resolve against this.
READ_FROM = f"{ROOT.as_uri()}/"
PROVIDERS = ("github_com",)
GENERATED = {
    path: schema for each in PROVIDERS for path, schema in generate(CATALOGUE, each).items()
}
CASES = Path(__file__).parent / "cases"
CONFIG = sorted(CASES.glob("**/.treepos/**/*.yaml"))
WORDS = ("description", "title", "examples", "$comment")  # what a PATCH may change
STDERR = "stderr.txt"
# An error a case expects in a config file, by its code and the file: `(.treepos@local:org.yaml:15`
REFUSED = re.compile(
    r"^error (unknown_field|version_not_accepted|schema_invalid) .*\([^@()]*@[^:]*:([^:]+):\d+",
    re.MULTILINE,
)
# The refusals a schema always makes too. The engine checks more than a schema can, such as a
# field path's syntax, so a file it refuses as schema_invalid may still match its schema.
CAUGHT = ("unknown_field", "version_not_accepted")


def text(schema: object) -> str:
    return json.dumps(schema, indent=2, ensure_ascii=False) + "\n"


def released() -> list[tuple[str, Line]]:
    """Each line `released.txt` lists, `<kind> <MAJOR.MINOR>`, in the order written."""
    lines: list[tuple[str, Line]] = []
    for written in RELEASED.read_text(encoding="utf-8").splitlines():
        entry = written.split("#")[0].strip()
        if entry:
            kind, line = entry.split(" ")
            lines.append((kind, Line.parse(line)))
    return lines


def committed() -> dict[str, Any]:
    return {
        path.relative_to(ROOT).as_posix(): json.loads(path.read_text(encoding="utf-8"))
        for path in ROOT.rglob("*.json")
    }


def named(path: str) -> tuple[str, str]:
    """The kind and line a schema's path names; for any ref's or any policy's, no kind."""
    parts = path.split("/")
    line = parts[-1].removesuffix(".json").removesuffix(RESOLVED)
    return "/".join(parts[1:-1]), line


def is_released(path: str, lines: list[tuple[str, Line]] | None = None) -> bool:
    """Whether the schema at `path` is a line `lines` lists, or `released.txt` by default."""
    kind, line = named(path)
    listed = released() if lines is None else lines
    return any(kind == each and line == str(each_line) for each, each_line in listed)


def grows(path: str) -> bool:
    kind, _ = named(path)
    return not kind or (kind in CATALOGUE and CATALOGUE.role(kind) is Role.CONTRACT)


def meaning(node: Any) -> Any:
    """A schema as it accepts files: without the words a PATCH may change."""
    if isinstance(node, list):
        return [meaning(each) for each in cast(list[Any], node)]
    if not isinstance(node, dict):
        return node
    kept: dict[str, Any] = {}
    for key, value in cast(dict[str, Any], node).items():
        if key in WORDS:
            continue
        if key == "properties":  # names, each with a schema
            kept[key] = {name: meaning(each) for name, each in cast(dict[str, Any], value).items()}
        else:
            kept[key] = value if key in VALUES else meaning(value)
    return kept


def alternatives(path: str, schema: Any) -> set[str]:
    """The schemas a growing schema's alternatives name, by path."""
    here = posixpath.dirname(path)
    return {posixpath.normpath(posixpath.join(here, each["$ref"])) for each in schema["anyOf"]}


def refused(
    path: str, old: Any, new: Any | None, lines: list[tuple[str, Line]] | None = None
) -> str | None:
    """Why the committed schema at `path` may not become `new`, or None if it may, with the
    released lines `lines`, or those of `released.txt` by default."""
    listed = released() if lines is None else lines
    if new is None:
        return f"{path} is released, and is never removed" if is_released(path, listed) else None
    if grows(path) and (not named(path)[0] or is_released(path, listed)):
        gone = alternatives(path, old) - alternatives(path, new)
        lost = sorted(each for each in gone if is_released(each, listed))
        if lost:
            return f"{path} grows, and may only gain alternatives, but loses {', '.join(lost)}"
        rest = {k: v for k, v in old.items() if k != "anyOf"}
        if meaning(rest) != meaning({k: v for k, v in new.items() if k != "anyOf"}):
            return f"{path} grows, and may change only in its alternatives"
        return None
    if is_released(path, listed) and meaning(old) != meaning(new):
        return (
            f"{path} is released, and may change only in its descriptions, titles and examples:"
            " a change to what it accepts is a new line"
        )
    return None


def test_a_released_schema_may_change_its_words_but_not_what_it_accepts() -> None:
    path, lines = "github_com/team/0.1.json", [("team", Line(0, 1))]
    old = GENERATED[path]
    reworded = {**old, "title": "a team", "description": "reworded"}
    assert refused(path, old, reworded, lines) is None
    stricter = {**old, "required": [*old["required"], "description"]}
    assert "is released" in (refused(path, old, stricter, lines) or "")
    assert "never removed" in (refused(path, old, None, lines) or "")
    assert refused(path, old, stricter, []) is None  # until it's released, it may change


def test_a_growing_schema_may_gain_alternatives_but_never_lose_a_released_one() -> None:
    path, lines = "github_com/any-ref.json", [("ref", Line(0, 1))]
    old = GENERATED[path]
    gained = {**old, "anyOf": [*old["anyOf"], {"$ref": "ref/0.2.json"}]}
    assert refused(path, old, gained, lines) is None
    lost = refused(path, old, {**old, "anyOf": []}, lines)
    assert "loses github_com/ref/0.1.json" in (lost or "")


def test_released_lists_each_line_once_in_order() -> None:
    listed = released()
    assert listed == sorted(set(listed))
    for kind, line in listed:
        assert line in CATALOGUE.lines(kind), f"{kind} {line} isn't a line the engine reads"


def differing(files: dict[str, Any]) -> tuple[list[str], list[str]]:
    """The files the generator doesn't write, and those it writes otherwise or not yet."""
    stale = sorted(set(files) - set(GENERATED))
    differ = [
        path
        for path, schema in GENERATED.items()
        if path not in files or text(files[path]) != text(schema)
    ]
    return stale, differ


# Before the freeze below, so that an update writes the files the freeze then reads.
def test_each_schema_file_is_what_the_generator_writes(update_golden: bool) -> None:
    files = committed()
    stale, differ = differing(files)
    if update_golden:
        for path in differ:
            if refused(path, files[path], GENERATED[path]) if path in files else is_released(path):
                continue  # a released schema that's gone is never written afresh
            (ROOT / path).parent.mkdir(parents=True, exist_ok=True)
            (ROOT / path).write_text(text(GENERATED[path]), encoding="utf-8", newline="\n")
        for path in stale:
            if refused(path, files[path], None) is None:
                (ROOT / path).unlink()
        stale, differ = differing(committed())
    assert not stale, f"not written by the generator: {', '.join(stale)}"
    assert not differ, (
        f"not what the generator writes: {', '.join(differ)}; "
        "`pytest --update-golden` rewrites them, for review in the diff"
    )


def test_a_released_schema_keeps_what_it_accepts() -> None:
    files = committed()
    problems = [
        reason
        for path, schema in files.items()
        if (reason := refused(path, schema, GENERATED.get(path))) is not None
    ]
    problems += [
        f"{path} is released, but isn't committed"
        for path in GENERATED
        if is_released(path) and path not in files
    ]
    assert not problems, "\n".join(problems)


@pytest.fixture(scope="module")
def registry() -> Registry[Any]:
    empty: Registry[Any] = Registry()
    return empty.with_resources(
        (f"{READ_FROM}{path}", DRAFT202012.create_resource(schema))
        for path, schema in committed().items()
    )


def refusal(path: Path) -> str | None:
    """The schema error the file's case expects the engine to report in it, if any."""
    case = next(each for each in path.parents if (each / "case.yaml").exists())
    stderr = case / "expected" / STDERR
    written = stderr.read_text(encoding="utf-8") if stderr.exists() else ""
    within = path.relative_to(next(each for each in path.parents if each.name == ".treepos"))
    return next(
        (match[1] for match in REFUSED.finditer(written) if match[2] == within.as_posix()), None
    )


@pytest.mark.parametrize("path", CONFIG, ids=lambda path: path.relative_to(CASES).as_posix())
def test_a_case_config_file_matches_its_schema_unless_the_engine_refuses_it(
    path: Path, registry: Registry[Any]
) -> None:
    document = parse(path.read_text(encoding="utf-8"), file=path.name).value
    assert isinstance(document, dict)
    document = cast(dict[str, Any], document)
    line = SemVer.parse(document["version"]).line
    schema = {"$ref": f"{READ_FROM}{PROVIDERS[0]}/{document['kind']}/{line}.json"}
    validator = Draft202012Validator(schema, registry=registry)
    # jsonschema's stubs leave its deprecated two-argument overload untyped
    found = validator.iter_errors(document)  # pyright: ignore[reportUnknownMemberType]
    errors = [f"{list(e.absolute_path)}: {e.message}" for e in found]
    refused_as = refusal(path)
    if refused_as is None:
        assert not errors, "\n".join(errors)
    elif refused_as in CAUGHT:
        assert errors, f"the engine refuses it ({refused_as}), but its schema doesn't"
