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


TEAMS = Scope(frozenset({"team"}), frozenset({"node_held"}))


def _plan(operations: list[dict[str, Any]], findings: list[dict[str, Any]]) -> bytes:
    counts = {"error": 0, "warning": 0, "info": 0}
    plan = {
        "command": "plan",
        "ok": True,
        "counts": counts,
        "findings": findings,
        "applicable": True,
        "held": [],
        "operations": operations,
    }
    return (json.dumps(plan, indent=2) + "\n").encode()


def _op(at: int, kind: str, needs: list[int]) -> dict[str, Any]:
    return {"id": at, "target": {"kind": kind}, "needs": needs}


def test_a_scoped_plan_keeps_its_kinds_operations_numbered_among_themselves() -> None:
    ops = [_op(1, "org_member", []), _op(2, "team", []), _op(3, "team", [1, 2])]
    kept = json.loads(scoped("treepos-plan.json", _plan(ops, []), TEAMS))["operations"]
    assert kept == [_op(1, "team", []), _op(2, "team", [1])]


def test_a_scoped_plan_keeps_what_the_run_decided_and_none_of_its_header() -> None:
    plan = json.loads(_plan([], []))
    plan |= {"engine": {"version": "9.9.9"}, "tree_id": "812044"}
    data = (json.dumps(plan, indent=2) + "\n").encode()
    assert list(json.loads(scoped("treepos-plan.json", data, TEAMS))) == list(DECIDED)


def test_a_scoped_plan_keeps_its_codes_findings_and_counts_them() -> None:
    held = {"code": "node_held", "level": "warning"}
    findings = [held, {"code": "repo_claimed", "level": "warning"}]
    plan = json.loads(scoped("treepos-plan.json", _plan([], findings), TEAMS))
    assert (plan["findings"], plan["counts"]) == ([held], {"error": 0, "warning": 1, "info": 0})


def test_a_scoped_plan_keeps_every_error_so_a_case_failing_on_one_says_why() -> None:
    error = {"code": "unknown_field", "level": "error"}
    plan = json.loads(scoped("treepos-plan.json", _plan([], [error]), TEAMS))
    assert (plan["findings"], plan["counts"]) == ([error], {"error": 1, "warning": 0, "info": 0})


def test_a_scoped_plan_keeps_each_held_node_with_every_code_that_holds_it() -> None:
    plan = json.loads(_plan([], []))
    plan["held"] = [{"node": "acme", "codes": ["unknown_field"]}]
    data = (json.dumps(plan, indent=2) + "\n").encode()
    assert json.loads(scoped("treepos-plan.json", data, TEAMS))["held"] == plan["held"]


def test_a_scoped_stderr_drops_an_info_it_is_not_about() -> None:
    assert scoped(STDERR, b"info repo_claimed acme: claimed\n", TEAMS) == b""


def test_a_scoped_stderr_keeps_every_error_line() -> None:
    err = b"error unknown_field acme: isn't a field\n"
    assert scoped(STDERR, err, TEAMS) == err


def test_a_scoped_stderr_keeps_its_codes_findings_and_every_line_that_isnt_one() -> None:
    err = (
        b"warning node_held acme: held\nwarning repo_claimed acme: claimed\ntreepos plan: stopped\n"
    )
    assert scoped(STDERR, err, TEAMS) == b"warning node_held acme: held\ntreepos plan: stopped\n"


def test_a_case_about_all_operations_keeps_every_kind() -> None:
    assert scope({"operations": "all"}) == Scope(frozenset(OBJECT_TYPES), frozenset())


def test_a_case_about_all_of_its_output_keeps_it_whole() -> None:
    plan = _plan([_op(1, "repository", [])], [{"code": "repo_claimed", "level": "warning"}])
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
