"""Each kind line's snapshot in `tests/snapshots/`: what its schema shows it accepts, frozen once
released.

A line's snapshot is the JSON Schema pydantic writes for its envelope, with each shared type written
in place, and the lines its version accepts in each field that holds objects. The rules it's held
to, and what it can't show, are in docs/contributing/testing.md#snapshots.
"""

import json
from pathlib import Path
from typing import Any, cast

import pytest

from treepos.catalogue import CATALOGUE
from treepos.core.versions import Line
from treepos.framework.kind import KindDef

ROOT = Path(__file__).parent / "snapshots"
RELEASED = ROOT / "released.txt"
GENERATED = "Generated from the kind line's model by tests/test_snapshots.py"
WORDS = ("title", "description", "examples", "$comment")  # what a PATCH may change
VALUES = ("default", "const", "enum", "examples")  # keywords whose values are config, not schemas
UNORDERED = (
    "required",
    "enum",
    "anyOf",
    "oneOf",
    "allOf",
    "type",
)  # lists whose order means nothing
# pydantic writes a list's size limit as a string's when the list's type is a def of its own
SIZES = {"maxLength": "maxItems", "minLength": "minItems"}

type Schema = dict[str, Any]
type Lines = list[tuple[str, Line]]


def snapshot(definition: KindDef[Any]) -> Schema:
    """What a kind line accepts: its envelope's schema, and the lines each holding field takes."""
    schema = definition.envelope.model_json_schema()
    defs = cast(dict[str, Schema], schema.pop("$defs", {}))
    accepts = {
        field: {kind: sorted(str(line) for line in lines) for kind, lines in sorted(kinds.items())}
        for field, kinds in sorted(definition.accepts.items())
    }
    return {"$comment": GENERATED, **inline(schema, defs, ()), "accepts": accepts}


def inline(node: Any, defs: dict[str, Schema], seen: tuple[str, ...]) -> Any:
    """`node` with each `$ref` replaced by the def it names, so a shared type is written in each
    snapshot that uses it, and renaming a class changes only a title."""
    if isinstance(node, list):
        return [inline(each, defs, seen) for each in cast(list[Any], node)]
    if not isinstance(node, dict):
        return node
    out: Schema = {}
    for key, value in cast(Schema, node).items():
        if key == "properties":  # names, each with a schema
            value = {name: inline(each, defs, seen) for name, each in cast(Schema, value).items()}
        elif key not in VALUES:
            value = inline(value, defs, seen)
        out[key] = value
    ref = out.pop("$ref", None)
    if ref is None:
        return out
    name = cast(str, ref).removeprefix("#/$defs/")
    if name in seen:
        raise ValueError(f"{' > '.join((*seen, name))}: a model can't hold itself")
    written = cast(Schema, inline(defs[name], defs, (*seen, name)))
    if written.get("type") == "array":
        out = {SIZES.get(key, key): value for key, value in out.items()}
    return {**written, **out}


GENERATED_SNAPSHOTS = {
    f"{name}/{line}.json": snapshot(definition)
    for name in CATALOGUE.kinds
    for line, definition in CATALOGUE.lines(name).items()
}


def text(schema: object) -> str:
    return json.dumps(schema, indent=2, ensure_ascii=False) + "\n"


def released(written: str) -> Lines:
    """Each line a `released.txt` lists, `<kind> <MAJOR.MINOR>` with `#` comments, in order."""
    lines: Lines = []
    for number, each in enumerate(written.splitlines(), start=1):
        entry = each.split("#")[0].split()
        if len(entry) not in (0, 2):
            raise ValueError(f"released.txt:{number}: write `<kind> <MAJOR.MINOR>`, not {each!r}")
        if entry:
            lines.append((entry[0], Line.parse(entry[1])))
    return lines


def committed(root: Path) -> dict[str, Any]:
    return {
        path.relative_to(root).as_posix(): json.loads(path.read_text(encoding="utf-8"))
        for path in root.rglob("*.json")
    }


def is_released(path: str, lines: Lines) -> bool:
    kind, line = path.removesuffix(".json").rsplit("/", 1)
    return any(kind == each and line == str(each_line) for each, each_line in lines)


def meaning(node: Any, key: str = "") -> Any:
    """A snapshot as it accepts files: without the words a PATCH may change, and with the lists
    whose order means nothing in one order."""
    if isinstance(node, list):
        items = [meaning(each) for each in cast(list[Any], node)]
        return sorted(items, key=text) if key in UNORDERED else items
    if not isinstance(node, dict):
        return node
    kept: Schema = {}
    for name, value in cast(Schema, node).items():
        if name in WORDS:
            continue
        if name == "properties":  # names, each with a schema
            kept[name] = {field: meaning(each) for field, each in cast(Schema, value).items()}
        elif name in VALUES and name not in UNORDERED:
            kept[name] = value
        else:
            kept[name] = meaning(value, name)
    return kept


def refused(path: str, old: Any, new: Any | None, lines: Lines) -> str | None:
    """Why the committed snapshot at `path` may not become `new`, with the released `lines`."""
    if not is_released(path, lines):
        return None
    if new is None:
        return f"{path} is released, and is never removed"
    if meaning(old) != meaning(new):
        return (
            f"{path} is released, and may change only in its descriptions, titles and examples:"
            " a change to what it accepts is a new line"
        )
    return None


def update(root: Path, generated: dict[str, Schema], lines: Lines) -> list[str]:
    """Rewrite the snapshots under `root` to `generated`, but for what a released line refuses;
    each refusal, why."""
    files = committed(root)
    refusals: list[str] = []
    for path, new in generated.items():
        if path in files and text(files[path]) == text(new):
            continue
        reason = refused(path, files[path], new, lines) if path in files else None
        if path not in files and is_released(path, lines):
            reason = f"{path} is released, and is never written afresh once it's gone"
        if reason is not None:
            refusals.append(reason)
            continue
        (root / path).parent.mkdir(parents=True, exist_ok=True)
        (root / path).write_text(text(new), encoding="utf-8", newline="\n")
    for path in sorted(set(files) - set(generated)):
        if (reason := refused(path, files[path], None, lines)) is not None:
            refusals.append(reason)
        else:
            (root / path).unlink()
    return refusals


def test_a_snapshot_holds_its_shared_types_and_what_each_field_accepts() -> None:
    team = GENERATED_SNAPSHOTS["team/0.1.json"]
    assert team["properties"]["handle"]["pattern"] == "^[a-z0-9]+(-[a-z0-9]+)*$"
    assert "$ref" not in text(team)
    config = GENERATED_SNAPSHOTS["repository_config/0.1.json"]
    assert config["accepts"] == {
        "repositories": {"repository": ["0.1"]},
        "teams": {"team": ["0.1"]},
    }
    topics = config["properties"]["spec"]["properties"]["github"]["properties"]["topics"]
    assert (topics["maxItems"], "maxLength" in topics) == (20, False)


def test_a_model_that_holds_itself_is_refused() -> None:
    with pytest.raises(ValueError, match="A > A: a model can't hold itself"):
        inline({"$ref": "#/$defs/A"}, {"A": {"$ref": "#/$defs/A"}}, ())


def test_a_released_snapshot_may_change_its_words_and_order_but_not_what_it_accepts() -> None:
    path, lines = "team/0.1.json", [("team", Line(0, 1))]
    old = GENERATED_SNAPSHOTS[path]
    reworded = {**old, "title": "a team", "description": "reworded"}
    reordered = {**old, "required": list(reversed(old["required"]))}
    assert (refused(path, old, reworded, lines), refused(path, old, reordered, lines)) == (
        None,
        None,
    )
    stricter = {**old, "required": [*old["required"], "description"]}
    wider = {**old, "accepts": {"github.members": {"member_source": ["0.1", "0.2"]}}}
    for changed in (stricter, wider):
        assert "is released" in (refused(path, old, changed, lines) or "")
    assert "never removed" in (refused(path, old, None, lines) or "")
    assert refused(path, old, stricter, []) is None  # until it's released, it may change


def test_an_update_rewrites_what_it_may_and_says_why_it_wont_the_rest(tmp_path: Path) -> None:
    team, kept = GENERATED_SNAPSHOTS["team/0.1.json"], GENERATED_SNAPSHOTS["account/0.1.json"]
    stricter = {**team, "required": [*team["required"], "description"]}
    (tmp_path / "team").mkdir()
    (tmp_path / "team" / "0.1.json").write_text(text(team), encoding="utf-8")
    generated = {"team/0.1.json": stricter, "account/0.1.json": kept, "gone/0.1.json": kept}
    lines = [("team", Line(0, 1)), ("gone", Line(0, 1))]
    refusals = update(tmp_path, generated, lines)
    assert [reason.split(",")[0] for reason in refusals] == [
        "team/0.1.json is released",
        "gone/0.1.json is released",
    ]
    assert committed(tmp_path) == {"team/0.1.json": team, "account/0.1.json": kept}


def test_released_lists_each_line_once_in_order() -> None:
    listed = released(RELEASED.read_text(encoding="utf-8"))
    assert listed == sorted(set(listed))
    for kind, line in listed:
        assert line in CATALOGUE.lines(kind), f"{kind} {line} isn't a line the engine reads"
    with pytest.raises(ValueError, match=r"released.txt:2: write"):
        released("team 0.1\nteam\n")


# Before the freeze below, so that an update writes the files the freeze then reads.
def test_each_snapshot_is_what_its_line_gives(update_golden: bool) -> None:
    lines = released(RELEASED.read_text(encoding="utf-8"))
    refusals = update(ROOT, GENERATED_SNAPSHOTS, lines) if update_golden else []
    files = committed(ROOT)
    stale = sorted(set(files) - set(GENERATED_SNAPSHOTS))
    differ = [
        path
        for path, schema in GENERATED_SNAPSHOTS.items()
        if path not in files or text(files[path]) != text(schema)
    ]
    assert not refusals, "\n".join(refusals)
    assert not stale, f"no line gives these: {', '.join(stale)}"
    assert not differ, (
        f"not what their lines give: {', '.join(differ)}; "
        "`pytest --update-golden` rewrites them, for review in the diff"
    )


def test_a_released_line_keeps_what_it_accepts() -> None:
    files, lines = committed(ROOT), released(RELEASED.read_text(encoding="utf-8"))
    problems = [
        reason
        for path, schema in files.items()
        if (reason := refused(path, schema, GENERATED_SNAPSHOTS.get(path), lines)) is not None
    ]
    problems += [
        f"{path} is released, but isn't committed"
        for path in GENERATED_SNAPSHOTS
        if is_released(path, lines) and path not in files
    ]
    assert not problems, "\n".join(problems)
