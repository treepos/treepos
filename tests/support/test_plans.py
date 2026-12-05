"""A plan result's operations, by what each is."""

import json
from pathlib import Path

import pytest

from tests.support.plans import edited_plan, operation, planned, statuses

PLAN = {
    "operations": [
        {"id": 1, "op": "define", "target": {"kind": "mark_properties", "org": "acme"}},
        {"id": 2, "op": "create", "target": {"kind": "team", "org": "acme", "name": "devs"}},
        {"id": 3, "op": "delete", "target": {"kind": "team", "team_id": 7, "slug": "old"}},
    ]
}


def test_each_operation_is_its_op_and_its_targets_kind_in_order() -> None:
    assert planned(PLAN) == [("define", "mark_properties"), ("create", "team"), ("delete", "team")]


def test_an_operation_is_found_by_its_op_and_its_targets_kind_and_name_or_slug() -> None:
    assert operation(PLAN, "delete", "team", "old")["id"] == 3
    with pytest.raises(AssertionError, match="holds 0 create of team old"):
        operation(PLAN, "create", "team", "old")


def test_an_apply_results_statuses_are_by_operation_id() -> None:
    applied = {"operations": [{"id": 1, "status": "applied"}, {"id": 2, "status": "skipped"}]}
    assert statuses(applied) == {1: "applied", 2: "skipped"}


def test_an_edited_plan_is_written_back_as_changed_and_returned(tmp_path: Path) -> None:
    path = tmp_path / "plan.json"
    path.write_text(json.dumps(PLAN), encoding="utf-8")
    edited = edited_plan(path, lambda result: operation(result, "delete", "team", "old").clear())
    assert edited["operations"][2] == {}
    assert json.loads(path.read_text(encoding="utf-8")) == edited
    assert edited["operations"][:2] == PLAN["operations"][:2]
