"""Apply's result: the plan it applied, each operation's status, and whether all applied."""

import json
from pathlib import Path
from typing import Any

from tests.support.repo import TREE_ID
from tests.support.runner_repo import acme, runner_repo
from tests.support.walk import written

from treepos.pipeline.apply.result import apply_result
from treepos.pipeline.apply.run import run_apply
from treepos.pipeline.live import LiveStateFile
from treepos.pipeline.plan.result import plan_result
from treepos.pipeline.plan.run import run_plan


def test_the_result_says_each_operations_status_and_whether_all_applied(tmp_path: Path) -> None:
    teams = [written("team", handle, github={"name": handle}) for handle in ("devs", "ops")]
    made = runner_repo(tmp_path, org=acme(teams=teams))
    live = LiveStateFile(made.live)
    plan: Any = plan_result(run_plan(made.top, tree_id=TREE_ID, live=live))
    made.plan.write_text(json.dumps(plan), encoding="utf-8")
    result: Any = apply_result(run_apply(made.plan, top=made.top, tree_id=TREE_ID, live=live))
    assert (result["command"], result["ok"], result["complete"]) == ("apply", True, True)
    assert result["plan_id"] == plan["plan_id"]
    assert len(plan["operations"]) == 2
    assert result["operations"] == [
        {"id": op["id"], "status": "applied", "reason": None} for op in plan["operations"]
    ]
