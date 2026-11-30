"""The result header: what every command's result starts with, as the result format says."""

from importlib.metadata import version

from treepos.core.codes import Code
from treepos.core.files import Checkout, Commit, FileAt
from treepos.core.findings import Finding
from treepos.core.json import JSON
from treepos.core.paths import FieldPath, NodePath
from treepos.pipeline.result.header import header

ACME = NodePath(("acme",))
ORG = FileAt("acme-runner", Checkout(), ".treepos/org.yaml")
WRONG = Finding(
    Code.UNKNOWN_FIELD,
    ACME,
    {"kind": "team", "line": "0.1"},
    FieldPath(("spec", "teams", 0, "spec", "colour")),
    ORG,
    9,
)
HELD = Finding(Code.NODE_HELD, ACME, {"codes": "unknown_field"})


def findings(*found: Finding) -> list[JSON]:
    written = header("plan", found, sources=(), preview=())["findings"]
    assert isinstance(written, list)
    return written


def test_the_header_names_the_format_the_command_and_the_engine() -> None:
    result = header("plan", (), sources=(), preview=())
    assert (result["result"], result["command"], result["engine"]) == (
        "0.1.0",
        "plan",
        {"version": version("treepos"), "ref": None},
    )


def test_the_engine_is_named_by_the_ref_of_the_action_that_ran_it_where_one_did() -> None:
    result = header("plan", (), sources=(), preview=(), engine_ref="aae42ddd878d")
    assert result["engine"] == {"version": version("treepos"), "ref": "aae42ddd878d"}


def test_findings_are_counted_by_level() -> None:
    counts = header("plan", (WRONG, HELD), sources=(), preview=())["counts"]
    assert counts == {"error": 1, "warning": 1, "info": 0}


def test_a_result_is_ok_only_without_errors() -> None:
    assert header("plan", (WRONG, HELD), sources=(), preview=())["ok"] is False
    assert header("plan", (HELD,), sources=(), preview=())["ok"] is True


def test_a_preview_names_its_reasons_and_each_source_override_read() -> None:
    result = header(
        "plan", (), sources=(("acme-runner", "/work/acme-runner"),), preview=("sources",)
    )
    assert result["sources"] == [{"key": "acme-runner", "path": "/work/acme-runner"}]
    assert result["preview"] == ["sources"]


def test_a_finding_says_its_code_level_node_summary_and_where_it_was_written() -> None:
    assert findings(WRONG) == [
        {
            "code": "unknown_field",
            "level": "error",
            "node": "acme",
            "summary": "isn't a field of team 0.1",
            "location": {
                "repo": "acme-runner",
                "revision": "local",
                "file": ".treepos/org.yaml",
                "line": 9,
            },
            "params": {"path": "spec.teams[0].spec.colour", "kind": "team", "line": "0.1"},
        }
    ]


def test_a_finding_in_no_file_has_no_location() -> None:
    [held] = findings(HELD)
    assert isinstance(held, dict)
    assert (held["location"], held["params"]) == (None, {"codes": "unknown_field"})


def test_a_file_at_a_commit_names_the_whole_sha() -> None:
    sha = "3f9c2e1a4b5c6d7e8f9a0b1c2d3e4f5a6b7c8d9e"
    pinned = Finding(Code.RENDER_ERROR, ACME, {"problem": "x"}, file=FileAt("r", Commit(sha), "a"))
    [finding] = findings(pinned)
    assert isinstance(finding, dict)
    location = finding["location"]
    assert isinstance(location, dict)
    assert location["revision"] == sha


def test_findings_are_ordered_by_node_file_and_line() -> None:
    later = Finding(Code.RENDER_ERROR, ACME, {"problem": "x"}, file=ORG, line=20)
    root = Finding(Code.RUNNER_OBJECT_INVALID, NodePath(), {"problem": "y"})
    nodes = [(f["node"], f["summary"]) for f in findings(later, WRONG, root) if isinstance(f, dict)]
    assert nodes == [("", "y"), ("acme", "isn't a field of team 0.1"), ("acme", "x")]
