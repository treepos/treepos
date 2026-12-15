"""What a test case compares: only what it's about, with what changes for no reason of its own
masked."""

import json
from typing import Any

import pytest

from tests.support.cases import (
    DECIDED,
    ENGINE_VERSION,
    STDERR,
    Scope,
    digest,
    masked,
    scope,
    scoped,
)
from treepos.catalogue import OBJECT_TYPES
from treepos.core.codes import Code, Severity
from treepos.github.type_names import ORG_MEMBER, REPOSITORY, TEAM
from treepos.pipeline.result.header import RESULT


def test_the_engine_version_is_masked_where_it_is_the_installed_treepos() -> None:
    data = f'{{"engine": {{\n    "version": "{ENGINE_VERSION}"\n  }}}}'.encode()
    assert masked(data) == b'{"engine": {\n    "version": "[VERSION]"\n  }}'


def test_only_the_engine_field_is_masked() -> None:
    data = f'{{"engine": {{"version": "9.9.9"}}, "version": "{ENGINE_VERSION}"}}'.encode()
    assert masked(data) == data


def test_the_result_format_version_is_masked_where_it_is_this_treepos() -> None:
    data = f'{{\n  "result": "{RESULT}",\n  "command": "plan"\n}}'.encode()
    assert masked(data) == b'{\n  "result": "[RESULT]",\n  "command": "plan"\n}'


def test_any_other_result_format_version_is_kept_so_it_fails() -> None:
    data = b'{\n  "result": "9.9.9"\n}'
    assert masked(data) == data


def test_only_the_results_own_format_field_is_masked() -> None:
    data = f'{{"nested": {{\n    "result": "{RESULT}"\n  }}}}'.encode()
    assert masked(data) == data


def test_the_snapshot_is_masked_where_it_is_of_the_live_state_read() -> None:
    live = b"orgs: {}\n"
    data = b'{"snapshot": "' + (digest(live) or b"") + b'"}'
    assert masked(data, live) == b'{"snapshot": "[SNAPSHOT]"}'


def test_a_snapshot_of_any_other_live_state_is_kept_so_it_fails() -> None:
    data = b'{"snapshot": "sha256:' + b"0" * 64 + b'"}'
    assert masked(data, b"orgs: {}\n") == data


TEAMS = scope({"operations": [TEAM], "findings": [Code.NODE_HELD.value]})


def _counts(*found: Severity) -> dict[str, int]:
    """A result's counts of findings, each level counted among `found`."""
    return {level.value: found.count(level) for level in Severity}


def _finding(code: Code) -> dict[str, str]:
    """A finding of `code`, as a result writes it, at its code's level."""
    return {"code": code.value, "level": code.info.severity.value}


def _line(level: Severity, code: Code, summary: str) -> bytes:
    """A finding's line on stderr."""
    return f"{level.value} {code.value} acme: {summary}\n".encode()


def _plan(operations: list[dict[str, Any]], findings: list[dict[str, Any]]) -> bytes:
    plan = {
        "command": "plan",
        "ok": True,
        "counts": _counts(),
        "findings": findings,
        "applicable": True,
        "held": [],
        "operations": operations,
    }
    return (json.dumps(plan, indent=2) + "\n").encode()


def _op(at: int, kind: str, needs: list[int]) -> dict[str, Any]:
    return {"id": at, "target": {"kind": kind}, "needs": needs}


def test_a_scoped_plan_keeps_its_kinds_operations_numbered_among_themselves() -> None:
    ops = [_op(1, ORG_MEMBER, []), _op(2, TEAM, []), _op(3, TEAM, [1, 2])]
    kept = json.loads(scoped("treepos-plan.json", _plan(ops, []), TEAMS))["operations"]
    assert kept == [_op(1, TEAM, []), _op(2, TEAM, [1])]


def test_a_scoped_plan_keeps_what_the_run_decided_and_none_of_its_header() -> None:
    plan = json.loads(_plan([], []))
    plan |= {"engine": {"version": "9.9.9"}, "tree_id": "812044"}
    data = (json.dumps(plan, indent=2) + "\n").encode()
    assert list(json.loads(scoped("treepos-plan.json", data, TEAMS))) == list(DECIDED)


def test_a_scoped_plan_keeps_its_codes_findings_and_counts_them() -> None:
    held = _finding(Code.NODE_HELD)
    findings = [held, _finding(Code.REPO_CLAIMED)]
    plan = json.loads(scoped("treepos-plan.json", _plan([], findings), TEAMS))
    assert (plan["findings"], plan["counts"]) == ([held], _counts(Severity.WARNING))


def test_a_scoped_plan_keeps_every_error_so_a_case_failing_on_one_says_why() -> None:
    error = _finding(Code.UNKNOWN_FIELD)
    plan = json.loads(scoped("treepos-plan.json", _plan([], [error]), TEAMS))
    assert (plan["findings"], plan["counts"]) == ([error], _counts(Severity.ERROR))


def test_a_scoped_plan_keeps_each_held_node_with_every_code_that_holds_it() -> None:
    plan = json.loads(_plan([], []))
    plan["held"] = [{"node": "acme", "codes": [Code.UNKNOWN_FIELD.value]}]
    data = (json.dumps(plan, indent=2) + "\n").encode()
    assert json.loads(scoped("treepos-plan.json", data, TEAMS))["held"] == plan["held"]


def test_a_scoped_stderr_drops_an_info_it_is_not_about() -> None:
    info = _line(Severity.INFO, Code.REPO_CLAIMED, "claimed")
    assert scoped(STDERR, info, TEAMS) == b""


def test_a_scoped_stderr_keeps_every_error_line() -> None:
    err = _line(Severity.ERROR, Code.UNKNOWN_FIELD, "isn't a field")
    assert scoped(STDERR, err, TEAMS) == err


def test_a_scoped_stderr_keeps_its_codes_findings_and_every_line_that_isnt_one() -> None:
    held = _line(Severity.WARNING, Code.NODE_HELD, "held")
    claimed = _line(Severity.WARNING, Code.REPO_CLAIMED, "claimed")
    stopped = b"treepos plan: stopped\n"
    assert scoped(STDERR, held + claimed + stopped, TEAMS) == held + stopped


def test_a_case_about_all_operations_keeps_every_kind() -> None:
    assert scope({"operations": "all"}) == Scope(frozenset(OBJECT_TYPES), frozenset())


def test_a_case_about_all_of_its_output_keeps_it_whole() -> None:
    plan = _plan([_op(1, REPOSITORY, [])], [_finding(Code.REPO_CLAIMED)])
    assert scoped("treepos-plan.json", plan, scope("all")) == plan


def test_a_scope_names_only_object_types_and_codes() -> None:
    with pytest.raises(ValueError, match=r"\['teams', 'repo_claim'\]"):
        scope({"operations": ["teams"], "findings": ["repo_claim"]})


@pytest.mark.parametrize(
    "about", [None, {}, {"operations": None}, {"operations": []}, {"kinds": ["team"]}]
)
def test_a_scope_is_all_or_lists_what_a_case_shows(about: object) -> None:
    with pytest.raises(ValueError, match="about"):
        scope(about)
