"""Reading a plan file back for apply, and refusing one that can't be applied."""

import json
from pathlib import Path
from typing import Any

import pytest

from treepos.github.org_member.operations import Invite, Remove, SetRole
from treepos.github.org_member.type_name import TYPE_NAME as ORG_MEMBER
from treepos.github.team.model import Team
from treepos.github.team.operations import CreateTeam, DeleteTeam
from treepos.github.team.type_name import TYPE_NAME
from treepos.github.team_member.operations import Add, Demote
from treepos.github.team_member.operations import Remove as LeaveTeam
from treepos.github.team_member.type_name import TYPE_NAME as TEAM_MEMBER
from treepos.phases.reconcile.plan import Plan, Planned
from treepos.pipeline.apply.plan_file import read_plan
from treepos.pipeline.errors import BootstrapError
from treepos.pipeline.plan.result import plan_result
from treepos.pipeline.plan.run import PlanRun

SNAPSHOT = "sha256:abc"
ID = "0f8e2b7c-5d1a-4c3e-9b6f-2a7d4e8c1b90"
SEEN = {"id": 2, "name": "old", "privacy": "secret", "parent": None}
MEMBER = {"role": "member", "pending": False}
OPERATIONS = (  # one of each type's operations, so each is read back through the plan file
    Planned(TYPE_NAME, CreateTeam(Team(name="devs", privacy="closed")), None),
    Planned(ORG_MEMBER, Invite(7, "member"), None),
    Planned(ORG_MEMBER, SetRole(8, "owner", expect=MEMBER), None),
    Planned(TEAM_MEMBER, Add("devs", 7), None, needs=(0, 1)),
    Planned(TEAM_MEMBER, Demote("ops", 8, expect={"role": "maintainer"}), None),
    Planned(TYPE_NAME, DeleteTeam("old", expect=SEEN), None, needs=(0, 1, 2, 3, 4)),
    Planned(ORG_MEMBER, Remove(9, expect=MEMBER), None, needs=(0, 1, 2, 3, 4)),
    Planned(
        TEAM_MEMBER, LeaveTeam("ops", 6, expect={"role": "member"}), None, needs=(0, 1, 2, 3, 4)
    ),
)


def written(tmp_path: Path, **changed: Any) -> Path:
    """A plan file for `OPERATIONS`, previewed against `SNAPSHOT`, with `changed` fields."""
    result = plan_result(PlanRun((), Plan("acme", OPERATIONS), ("sources",), snapshot=SNAPSHOT))
    path = tmp_path / "plan.json"
    path.write_text(json.dumps(result | changed), encoding="utf-8")
    return path


def test_a_preview_reads_back_against_the_live_state_it_was_planned_from(tmp_path: Path) -> None:
    read = read_plan(written(tmp_path), org="acme", snapshot=SNAPSHOT)
    assert read.plan == Plan("acme", OPERATIONS)


def test_a_plan_is_read_back_with_its_id(tmp_path: Path) -> None:
    read = read_plan(written(tmp_path, plan_id=ID), org="acme", snapshot=SNAPSHOT)
    assert read.plan_id == ID


@pytest.mark.parametrize(
    "plan_id",
    [
        None,
        "",
        "2026-11-11T07-37Z",
        7,
        ID.upper(),
        f"{{{ID}}}",
        f"urn:uuid:{ID}",
        ID.replace("-", ""),
    ],
    ids=repr,
)
def test_a_plan_not_named_by_a_uuid_is_refused(tmp_path: Path, plan_id: object) -> None:
    with pytest.raises(BootstrapError, match="isn't named by a plan_id"):
        read_plan(written(tmp_path, plan_id=plan_id), org="acme", snapshot=SNAPSHOT)


def test_a_preview_is_refused_against_any_other_live_state(tmp_path: Path) -> None:
    with pytest.raises(BootstrapError, match="planned against another live state"):
        read_plan(written(tmp_path), org="acme", snapshot="sha256:def")


def test_a_plan_read_with_a_raw_token_is_never_applied(tmp_path: Path) -> None:
    with pytest.raises(BootstrapError, match="raw_token"):
        read_plan(
            written(tmp_path, preview=["raw_token", "sources"]), org="acme", snapshot=SNAPSHOT
        )


def test_a_preview_for_another_reason_is_refused(tmp_path: Path) -> None:
    with pytest.raises(BootstrapError, match="below_root"):
        read_plan(
            written(tmp_path, preview=["sources", "below_root"]), org="acme", snapshot=SNAPSHOT
        )


def test_a_plan_an_error_stopped_is_refused(tmp_path: Path) -> None:
    stopped = [{"code": "runner_object_invalid", "level": "error"}]
    with pytest.raises(BootstrapError, match="runner_object_invalid"):
        read_plan(written(tmp_path, findings=stopped), org="acme", snapshot=SNAPSHOT)


def test_a_result_of_another_command_is_refused(tmp_path: Path) -> None:
    with pytest.raises(BootstrapError, match="isn't a plan"):
        read_plan(written(tmp_path, command="apply"), org="acme", snapshot=SNAPSHOT)


def test_a_plan_in_another_result_format_is_refused_naming_its_format(tmp_path: Path) -> None:
    with pytest.raises(BootstrapError, match=r"result format 0\.1\.0, not .*: plan again"):
        read_plan(written(tmp_path, result="0.1.0"), org="acme", snapshot=SNAPSHOT)


def test_an_operation_its_type_cant_read_back_is_refused(tmp_path: Path) -> None:
    path = written(tmp_path)
    result = json.loads(path.read_text(encoding="utf-8"))
    result["operations"][0]["target"]["org"] = "other"
    path.write_text(json.dumps(result), encoding="utf-8")
    with pytest.raises(BootstrapError, match=r"operation 1: .*other"):
        read_plan(path, org="acme", snapshot=SNAPSHOT)


@pytest.mark.parametrize(
    ("operations", "says"),
    [
        ([{"id": 2}], "ids"),
        ([{"id": 1, "op": "create", "target": {"kind": "secret"}}], "secret"),
        ([{"id": 1, "op": "update", "target": {"kind": "organization"}}], "targets the org"),
        ([{"id": 1, "needs": [1]}], "needs"),
    ],
    ids=["ids out of order", "a type it doesn't know", "an org operation", "a need not before it"],
)
def test_operations_that_arent_a_plan_are_refused(
    tmp_path: Path, operations: list[dict[str, Any]], says: str
) -> None:
    base: dict[str, Any] = {"op": "create", "target": {"kind": TYPE_NAME}, "needs": []}
    shaped = [base | each for each in operations]
    with pytest.raises(BootstrapError, match=says):
        read_plan(written(tmp_path, operations=shaped), org="acme", snapshot=SNAPSHOT)


def test_a_file_that_isnt_json_is_refused(tmp_path: Path) -> None:
    path = tmp_path / "plan.json"
    path.write_text("{", encoding="utf-8")
    with pytest.raises(BootstrapError, match="isn't JSON"):
        read_plan(path, org="acme", snapshot=SNAPSHOT)


def test_an_applicable_plan_is_still_refused_against_another_live_state(tmp_path: Path) -> None:
    path = written(tmp_path, applicable=True, preview=[])
    with pytest.raises(BootstrapError, match="another live state"):
        read_plan(path, org="acme", snapshot="sha256:def")


def test_a_preview_whose_reasons_arent_listed_is_refused_saying_so(tmp_path: Path) -> None:
    with pytest.raises(BootstrapError, match="none listed"):
        read_plan(written(tmp_path, preview="sources"), org="acme", snapshot=SNAPSHOT)


@pytest.mark.parametrize(
    ("changed", "says"),
    [
        ({"operations": {}}, "operations isn't a list"),
        ({"operations": ["create"]}, "operation 1 isn't a JSON object"),
        ({"findings": "none"}, "findings isn't a list"),
    ],
    ids=["operations", "an operation", "findings"],
)
def test_a_plan_in_another_shape_is_refused_saying_why(
    tmp_path: Path, changed: dict[str, Any], says: str
) -> None:
    with pytest.raises(BootstrapError, match=says):
        read_plan(written(tmp_path, **changed), org="acme", snapshot=SNAPSHOT)


def test_a_need_written_as_true_isnt_an_id(tmp_path: Path) -> None:
    path = written(tmp_path)
    result = json.loads(path.read_text(encoding="utf-8"))
    result["operations"][1]["needs"] = [True]
    path.write_text(json.dumps(result), encoding="utf-8")
    with pytest.raises(BootstrapError, match="needs only"):
        read_plan(path, org="acme", snapshot=SNAPSHOT)


def test_a_plan_planned_against_github_with_no_preview_reads_back_for_github(
    tmp_path: Path,
) -> None:
    read = read_plan(written(tmp_path, preview=[], snapshot=None), org="acme", snapshot=None)
    assert read.plan == Plan("acme", OPERATIONS)


def test_a_plan_read_from_local_folders_is_never_applied_to_github(tmp_path: Path) -> None:
    with pytest.raises(BootstrapError, match="preview, so it can't be applied to GitHub"):
        read_plan(written(tmp_path, snapshot=None), org="acme", snapshot=None)


def test_a_plan_made_against_a_live_state_file_isnt_applied_to_github(tmp_path: Path) -> None:
    with pytest.raises(BootstrapError, match="planned against another live state"):
        read_plan(written(tmp_path, preview=[]), org="acme", snapshot=None)
