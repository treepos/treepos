"""A command's result as a Markdown summary: the counts, the operations as a table, the findings
as the log writes them, every value escaped, added to the file `--summary` names."""

import re
from collections.abc import Callable
from typing import Any

import pytest

from treepos.cli.log import line
from treepos.cli.summary import apply_summary, escape, plan_summary
from treepos.core.codes import Code
from treepos.core.findings import Finding
from treepos.core.paths import NodePath
from treepos.pipeline.result.header import header

INVITE = {
    "id": 1,
    "op": "invite",
    "target": {"kind": "org_member", "org": "acme", "account_id": 2},
    "changes": {"role": "member"},
}
ADD = {
    "id": 2,
    "op": "add",
    "target": {"kind": "team_member", "org": "acme", "team": "devs", "account_id": 2},
    "changes": {},
}
MARKS = {
    "id": 1,
    "op": "update",
    "target": {"kind": "mark_properties", "org": "acme"},
    "changes": {},
}
HOSTILE = "a|b\nc `d` <img src=x> [e](http://f) &lt;"


def planned(
    *operations: dict[str, Any],
    findings: tuple[Finding, ...] = (),
    org: str | None = "acme",
    preview: tuple[str, ...] = (),
) -> dict[str, Any]:
    result = header("plan", findings, preview=preview)
    applicable = org is not None and not preview
    return result | {"org": org, "applicable": applicable, "operations": list(operations)}


def applied(*steps: tuple[str, str | None], plan_id: str = "p1") -> dict[str, Any]:
    operations = [
        {"id": n, "status": status, "reason": reason} for n, (status, reason) in enumerate(steps, 1)
    ]
    return header("apply", (), preview=()) | {"plan_id": plan_id, "operations": operations}


def test_a_plan_says_its_counts_and_lists_each_operation_with_its_target_and_changes() -> None:
    assert plan_summary(planned(INVITE, ADD)) == (
        "### treepos plan\n\n"
        "Errors: 0, warnings: 0, info: 0. Operations to apply to acme: 2.\n\n"
        "| # | Operation | Target | Changes |\n"
        "| --- | --- | --- | --- |\n"
        "| 1 | invite | org\\_member account\\_id\\=2 | role |\n"
        '| 2 | add | team\\_member team\\=\\"devs\\" account\\_id\\=2 |  |\n'
    )


def test_a_target_of_only_its_kind_and_org_is_its_kind() -> None:
    assert "| 1 | update | mark\\_properties |  |" in plan_summary(planned(MARKS))


def test_a_plan_with_no_operations_says_there_are_no_changes_and_has_no_table() -> None:
    summary = plan_summary(planned())
    assert "No changes to acme." in summary
    assert "|" not in summary


def test_a_run_that_made_no_plan_says_so() -> None:
    assert "No plan could be made." in plan_summary(planned(org=None))


def test_a_preview_says_it_cant_be_applied_and_why_and_still_lists_its_operations() -> None:
    summary = plan_summary(planned(INVITE, preview=("raw_token",)))
    assert "A preview of acme, which can't be applied: raw\\_token." in summary
    assert "| 1 | invite |" in summary


def test_each_finding_is_the_log_line_escaped() -> None:
    finding = Finding(Code.NODE_HELD, NodePath(("acme", "site")), {"codes": "render_error"})
    result = planned(findings=(finding,))
    summary = plan_summary(result)
    assert summary.endswith(f"\n\n- {escape(line(result['findings'][0]))}\n")


def test_an_info_finding_is_counted_and_listed_like_any_other() -> None:
    finding = Finding(Code.CREDENTIAL_KEY_SIGNED_IN, NodePath(), {"key": "key 1's variable TOKEN"})
    result = planned(findings=(finding,))
    summary = plan_summary(result)
    assert "Errors: 0, warnings: 0, info: 1." in summary
    assert summary.endswith(f"\n\n- {escape(line(result['findings'][0]))}\n")


def test_a_result_with_no_findings_lists_none() -> None:
    assert not any(row.startswith("- ") for row in plan_summary(planned(INVITE)).splitlines())


def test_apply_describes_each_operation_from_the_plan_with_its_status_and_reason() -> None:
    result = applied(("applied", None), ("skipped", "unmet"))
    assert apply_summary(result, [INVITE, ADD]) == (
        "### treepos apply\n\n"
        "Errors: 0, warnings: 0, info: 0. Plan p1.\n\n"
        "| # | Operation | Target | Status |\n"
        "| --- | --- | --- | --- |\n"
        "| 1 | invite | org\\_member account\\_id\\=2 | applied |\n"
        '| 2 | add | team\\_member team\\=\\"devs\\" account\\_id\\=2 | skipped\\: unmet |\n'
    )


def test_text_is_one_line_with_every_punctuation_mark_escaped() -> None:
    assert escape(HOSTILE) == (
        "a\\|b c \\`d\\` \\<img src\\=x\\> \\[e\\]\\(http\\:\\/\\/f\\) \\&lt\\;"
    )


def _in_a_target() -> str:
    return plan_summary(
        planned(INVITE | {"target": {"kind": "team", "org": "acme", "name": HOSTILE}})
    )


def _in_a_reason() -> str:
    return apply_summary(applied(("failed", HOSTILE)), [INVITE])


def _in_a_plans_id() -> str:
    return apply_summary(applied(("applied", None), plan_id=HOSTILE), [INVITE])


def _in_an_org() -> str:
    return plan_summary(planned(INVITE, org=HOSTILE))


def _in_a_finding() -> str:
    finding = Finding(Code.UNKNOWN_FIELD, NodePath(("acme", HOSTILE)), {"kind": HOSTILE})
    return plan_summary(planned(INVITE, findings=(finding,)))


@pytest.mark.parametrize(
    "summary",
    [_in_a_target, _in_a_reason, _in_a_plans_id, _in_an_org, _in_a_finding],
    ids=["a target", "a reason", "a plan's id", "an org", "a finding"],
)
def test_no_value_breaks_out_of_its_place(summary: Callable[[], str]) -> None:
    bare = re.sub(r"\\.", "", summary())  # what's left once every escaped mark is taken out
    rows = [row for row in bare.splitlines() if row.startswith("| ")]
    assert rows
    assert all(row.count("|") == 5 for row in rows)
    assert not re.search(r"[<>\[\]()&`]", bare)
    assert not any(row.startswith("c ") for row in bare.splitlines())  # HOSTILE's second line
