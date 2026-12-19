"""Reading a plan file back for apply, and refusing one that can't be applied."""

import json
import re
from pathlib import Path
from typing import Any

import pytest

from treepos.github.org_member.operations import Invite, Remove, SetRole
from treepos.github.team.model import Team
from treepos.github.team.operations import CreateTeam, DeleteTeam
from treepos.github.team_member.operations import Add, Demote
from treepos.github.team_member.operations import Remove as LeaveTeam
from treepos.github.type_names import ORG_MEMBER, TEAM, TEAM_MEMBER
from treepos.phases.reconcile.plan import Plan, Planned
from treepos.pipeline.apply.plan_file import read_plan
from treepos.pipeline.errors import BootstrapError
from treepos.pipeline.plan.result import plan_result
from treepos.pipeline.plan.run import PlanRun
from treepos.pipeline.result.header import ENGINE

SNAPSHOT = "sha256:abc"
ID = "0f8e2b7c-5d1a-4c3e-9b6f-2a7d4e8c1b90"
SEEN = {"id": 2, "name": "old", "privacy": "secret", "parent": None}
MEMBER = {"role": "member", "pending": False}
OPERATIONS = (  # one of each type's operations, so each is read back through the plan file
    Planned(TEAM, CreateTeam(Team(name="devs", privacy="closed"))),
    Planned(ORG_MEMBER, Invite(7, "member")),
    Planned(ORG_MEMBER, SetRole(8, "owner", expect=MEMBER)),
    Planned(TEAM_MEMBER, Add("devs", 7), needs=(0, 1)),
    Planned(TEAM_MEMBER, Demote("ops", 8, expect={"role": "maintainer"})),
    Planned(TEAM, DeleteTeam("old", expect=SEEN), needs=(0, 1, 2, 3, 4)),
    Planned(ORG_MEMBER, Remove(9, expect=MEMBER), needs=(0, 1, 2, 3, 4)),
    Planned(
        TEAM_MEMBER,
        LeaveTeam("ops", 6, expect={"role": "member"}),
        needs=(0, 1, 2, 3, 4),
        verified=False,  # read back as it's written, as each operation's needs are
    ),
)


def written(tmp_path: Path, **changed: Any) -> Path:
    """A plan file for `OPERATIONS`, planned against `SNAPSHOT`, with `changed` fields."""
    result = plan_result(PlanRun((), Plan("acme", OPERATIONS), (), snapshot=SNAPSHOT))
    path = tmp_path / "plan.json"
    path.write_text(json.dumps(result | changed), encoding="utf-8")
    return path


def test_a_plan_reads_back_against_the_live_state_it_was_planned_from(tmp_path: Path) -> None:
    read = read_plan(written(tmp_path), snapshot=SNAPSHOT)
    assert read.plan == Plan("acme", OPERATIONS)


def test_a_plan_is_read_back_with_its_id(tmp_path: Path) -> None:
    read = read_plan(written(tmp_path, plan_id=ID), snapshot=SNAPSHOT)
    assert read.plan_id == ID


@pytest.mark.parametrize("plan_id", ["2026-11-11T07-37Z", ID.upper(), f"urn:uuid:{ID}"])
def test_a_plan_named_by_any_text_is_read_by_it(tmp_path: Path, plan_id: str) -> None:
    assert read_plan(written(tmp_path, plan_id=plan_id), snapshot=SNAPSHOT).plan_id == plan_id


@pytest.mark.parametrize(
    "plan_id",
    [None, "", 7, [ID]],
    ids=repr,
)
def test_a_plan_not_named_by_some_text_is_refused(tmp_path: Path, plan_id: object) -> None:
    with pytest.raises(BootstrapError, match="isn't named by a plan_id"):
        read_plan(written(tmp_path, plan_id=plan_id), snapshot=SNAPSHOT)


def test_a_plan_is_refused_against_any_other_live_state(tmp_path: Path) -> None:
    with pytest.raises(BootstrapError, match="planned against another live state"):
        read_plan(written(tmp_path), snapshot="sha256:def")


@pytest.mark.parametrize("snapshot", [SNAPSHOT, None], ids=["a live-state file", "GitHub"])
def test_a_plan_read_with_a_raw_token_is_never_applied(
    tmp_path: Path, snapshot: str | None
) -> None:
    path = written(tmp_path, preview=["raw_token"], snapshot=snapshot)
    with pytest.raises(BootstrapError, match=r"is a preview, so it can't be applied: raw_token$"):
        read_plan(path, snapshot=snapshot)


def test_a_preview_for_any_reason_is_refused(tmp_path: Path) -> None:
    with pytest.raises(BootstrapError, match="below_root"):
        read_plan(written(tmp_path, preview=["below_root"]), snapshot=SNAPSHOT)


def test_a_result_of_another_command_is_refused(tmp_path: Path) -> None:
    with pytest.raises(BootstrapError, match="isn't a plan"):
        read_plan(written(tmp_path, command="apply"), snapshot=SNAPSHOT)


def test_a_plan_another_treepos_made_is_refused_naming_its_version(tmp_path: Path) -> None:
    other = f"{ENGINE}.1"
    with pytest.raises(BootstrapError, match=rf"by treepos {re.escape(other)}, not .*: plan again"):
        read_plan(written(tmp_path, engine={"version": other}), snapshot=SNAPSHOT)


@pytest.mark.parametrize(
    "engine",
    [None, {}, {"version": 7}, ENGINE],
    ids=["none", "empty", "a number", "a bare version"],
)
def test_a_plan_that_doesnt_name_its_treepos_is_refused(tmp_path: Path, engine: object) -> None:
    with pytest.raises(BootstrapError, match=r"by a treepos it doesn't name, not treepos "):
        read_plan(written(tmp_path, engine=engine), snapshot=SNAPSHOT)


def test_a_plan_is_applied_to_the_org_it_names(tmp_path: Path) -> None:
    assert read_plan(written(tmp_path), snapshot=SNAPSHOT).plan.org == "acme"


@pytest.mark.parametrize("org", [None, "", 7], ids=["none", "empty", "a number"])
def test_a_plan_that_doesnt_name_its_org_is_refused(tmp_path: Path, org: object) -> None:
    with pytest.raises(BootstrapError, match="doesn't name its org"):
        read_plan(written(tmp_path, org=org), snapshot=SNAPSHOT)


def test_an_operation_its_type_cant_read_back_is_refused(tmp_path: Path) -> None:
    path = written(tmp_path)
    result = json.loads(path.read_text(encoding="utf-8"))
    result["operations"][0]["target"]["org"] = "other"
    path.write_text(json.dumps(result), encoding="utf-8")
    with pytest.raises(BootstrapError, match=r"operation 1: .*other"):
        read_plan(path, snapshot=SNAPSHOT)


@pytest.mark.parametrize(
    ("operations", "says"),
    [
        ([{"id": 2}], "ids"),
        ([{"id": 1, "op": "create", "target": {"kind": "secret"}, "verify": True}], "secret"),
        (
            [{"id": 1, "op": "update", "target": {"kind": "organization"}, "verify": True}],
            "targets the org",
        ),
        ([{"id": 1, "op": "create", "target": {"kind": "repository"}}], "verifies"),
        ([{"id": 1, "verify": "yes"}], "verifies"),
        ([{"id": 1, "needs": [1]}], "needs"),
    ],
    ids=[
        "ids out of order",
        "a type it doesn't know",
        "an org operation",
        "no verify",
        "a verify that isn't true or false",
        "a need not before it",
    ],
)
def test_operations_that_arent_a_plan_are_refused(
    tmp_path: Path, operations: list[dict[str, Any]], says: str
) -> None:
    base: dict[str, Any] = {"op": "create", "target": {"kind": TEAM}, "needs": []}
    shaped = [base | each for each in operations]
    with pytest.raises(BootstrapError, match=says):
        read_plan(written(tmp_path, operations=shaped), snapshot=SNAPSHOT)


def test_a_file_that_isnt_json_is_refused(tmp_path: Path) -> None:
    path = tmp_path / "plan.json"
    path.write_text("{", encoding="utf-8")
    with pytest.raises(BootstrapError, match="isn't JSON"):
        read_plan(path, snapshot=SNAPSHOT)


def test_a_preview_whose_reasons_arent_listed_is_refused_saying_so(tmp_path: Path) -> None:
    with pytest.raises(BootstrapError, match="none listed"):
        read_plan(written(tmp_path, preview="raw_token"), snapshot=SNAPSHOT)


@pytest.mark.parametrize(
    ("changed", "says"),
    [
        ({"operations": {}}, "operations isn't a list"),
        ({"operations": ["create"]}, "operation 1 isn't a JSON object"),
    ],
    ids=["operations", "an operation"],
)
def test_a_plan_in_another_shape_is_refused_saying_why(
    tmp_path: Path, changed: dict[str, Any], says: str
) -> None:
    with pytest.raises(BootstrapError, match=says):
        read_plan(written(tmp_path, **changed), snapshot=SNAPSHOT)


def test_a_need_written_as_true_isnt_an_id(tmp_path: Path) -> None:
    path = written(tmp_path)
    result = json.loads(path.read_text(encoding="utf-8"))
    result["operations"][1]["needs"] = [True]
    path.write_text(json.dumps(result), encoding="utf-8")
    with pytest.raises(BootstrapError, match="needs only"):
        read_plan(path, snapshot=SNAPSHOT)


def test_a_plan_planned_against_github_with_no_preview_reads_back_for_github(
    tmp_path: Path,
) -> None:
    read = read_plan(written(tmp_path, preview=[], snapshot=None), snapshot=None)
    assert read.plan == Plan("acme", OPERATIONS)


def test_a_plan_made_against_a_live_state_file_isnt_applied_to_github(tmp_path: Path) -> None:
    with pytest.raises(BootstrapError, match="planned against another live state"):
        read_plan(written(tmp_path, preview=[]), snapshot=None)
