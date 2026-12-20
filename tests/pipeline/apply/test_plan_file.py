"""Reading a plan file back for apply, and refusing one that can't be applied."""

import json
import re
from collections.abc import Callable
from dataclasses import dataclass
from functools import partial
from pathlib import Path
from typing import Any

import pytest
from tests.support.toy_type import toy_type

from treepos.framework.described import Described
from treepos.framework.object_type import ObjectType
from treepos.framework.plan_error import PlanError
from treepos.phases.reconcile.plan import Plan, Planned
from treepos.pipeline.apply.plan_file import read_plan
from treepos.pipeline.errors import BootstrapError
from treepos.pipeline.plan.result import plan_result
from treepos.pipeline.plan.run import PlanRun
from treepos.pipeline.result.header import ENGINE


@dataclass(frozen=True)
class Switch:  # an operation of the toy type: turn a lamp on or off
    lamp: str
    on: bool


LAMP = "lamp"  # the toy type's name


def _describe(switch: Switch, org: str) -> Described:
    return Described(
        "update", {"kind": LAMP, "org": org, "lamp": switch.lamp}, {}, {"on": switch.on}
    )


def _read_back(described: Described, org: str) -> Switch:
    target = described.target
    if target.get("org") != org:
        raise PlanError(f"a lamp is switched in the org {org}, not {target.get('org')}")
    return Switch(str(target["lamp"]), bool(described.changes["on"]))


def _address(lamp: str) -> str:
    return lamp


def _diff(desired: str, live: str | None) -> tuple[Switch, ...]:
    return ()


TYPES: dict[str, ObjectType[Any, Any]] = {
    LAMP: toy_type(LAMP, _address, _diff, describe=_describe, read_back=_read_back)
}
read_back = partial(read_plan, types=TYPES)

SNAPSHOT = "sha256:abc"
ID = "0f8e2b7c-5d1a-4c3e-9b6f-2a7d4e8c1b90"
OPERATIONS = (
    Planned(LAMP, Switch("hall", True)),
    Planned(LAMP, Switch("desk", False), needs=(0,)),
    Planned(LAMP, Switch("porch", True), needs=(0, 1), verified=False),
    Planned(LAMP, Switch("garden", False), needs=(2,)),  # a need past the first two ids
)


def written(tmp_path: Path, **changed: Any) -> Path:
    """A plan file for `OPERATIONS`, planned against `SNAPSHOT`, with `changed` fields."""
    result = plan_result(PlanRun((), Plan("acme", OPERATIONS), (), snapshot=SNAPSHOT), TYPES)
    path = tmp_path / "plan.json"
    path.write_text(json.dumps(result | changed), encoding="utf-8")
    return path


def rewritten(path: Path, change: Callable[[dict[str, Any]], object]) -> Path:
    """The plan file at `path`, its JSON changed in place by `change`."""
    result = json.loads(path.read_text(encoding="utf-8"))
    change(result)
    path.write_text(json.dumps(result), encoding="utf-8")
    return path


def test_a_plan_reads_back_against_the_live_state_it_was_planned_from(tmp_path: Path) -> None:
    read = read_back(written(tmp_path), snapshot=SNAPSHOT)
    assert read.plan == Plan("acme", OPERATIONS)


def test_a_plan_is_read_back_with_its_id(tmp_path: Path) -> None:
    read = read_back(written(tmp_path, plan_id=ID), snapshot=SNAPSHOT)
    assert read.plan_id == ID


@pytest.mark.parametrize("plan_id", ["2026-11-11T07-37Z", ID.upper(), f"urn:uuid:{ID}"])
def test_a_plan_named_by_any_text_is_read_by_it(tmp_path: Path, plan_id: str) -> None:
    assert read_back(written(tmp_path, plan_id=plan_id), snapshot=SNAPSHOT).plan_id == plan_id


@pytest.mark.parametrize(
    "plan_id",
    [None, "", 7, [ID]],
    ids=repr,
)
def test_a_plan_not_named_by_some_text_is_refused(tmp_path: Path, plan_id: object) -> None:
    with pytest.raises(BootstrapError, match="isn't named by a plan_id"):
        read_back(written(tmp_path, plan_id=plan_id), snapshot=SNAPSHOT)


def test_a_plan_is_refused_against_any_other_live_state(tmp_path: Path) -> None:
    with pytest.raises(BootstrapError, match="planned against another live state"):
        read_back(written(tmp_path), snapshot="sha256:def")


@pytest.mark.parametrize("snapshot", [SNAPSHOT, None], ids=["a live-state file", "GitHub"])
def test_a_plan_read_with_a_raw_token_is_never_applied(
    tmp_path: Path, snapshot: str | None
) -> None:
    path = written(tmp_path, preview=["raw_token"], snapshot=snapshot)
    with pytest.raises(BootstrapError, match=r"is a preview, so it can't be applied: raw_token$"):
        read_back(path, snapshot=snapshot)


def test_a_preview_for_any_reason_is_refused(tmp_path: Path) -> None:
    with pytest.raises(BootstrapError, match="below_root"):
        read_back(written(tmp_path, preview=["below_root"]), snapshot=SNAPSHOT)


@pytest.mark.parametrize("command", ["apply", "validate", None], ids=repr)
def test_a_result_of_another_command_or_none_is_refused(tmp_path: Path, command: object) -> None:
    with pytest.raises(BootstrapError, match="isn't a plan"):
        read_back(written(tmp_path, command=command), snapshot=SNAPSHOT)


def test_a_result_that_doesnt_say_its_command_is_refused(tmp_path: Path) -> None:
    path = rewritten(written(tmp_path), lambda result: result.pop("command"))
    with pytest.raises(BootstrapError, match="isn't a plan"):
        read_back(path, snapshot=SNAPSHOT)


def test_a_plan_another_treepos_made_is_refused_naming_its_version(tmp_path: Path) -> None:
    other = f"{ENGINE}.1"
    with pytest.raises(BootstrapError, match=rf"by treepos {re.escape(other)}, not .*: plan again"):
        read_back(written(tmp_path, engine={"version": other}), snapshot=SNAPSHOT)


@pytest.mark.parametrize(
    "engine",
    [None, {}, {"version": 7}, ENGINE],
    ids=["none", "empty", "a number", "a bare version"],
)
def test_a_plan_that_doesnt_name_its_treepos_is_refused(tmp_path: Path, engine: object) -> None:
    with pytest.raises(BootstrapError, match=r"by a treepos it doesn't name, not treepos "):
        read_back(written(tmp_path, engine=engine), snapshot=SNAPSHOT)


def test_a_plan_is_read_back_as_the_account_it_was_planned_as(tmp_path: Path) -> None:
    path = written(tmp_path, identity={"id": 123456789})
    assert read_back(path, snapshot=SNAPSHOT, identity=123456789).plan == Plan("acme", OPERATIONS)


@pytest.mark.parametrize("identity", [99, None], ids=["another account", "no account"])
def test_a_plan_is_refused_as_any_other_account(tmp_path: Path, identity: int | None) -> None:
    path = written(tmp_path, identity={"id": 123456789})
    with pytest.raises(BootstrapError, match="planned as account 123456789, but the runner"):
        read_back(path, snapshot=SNAPSHOT, identity=identity)


def test_a_plan_is_applied_to_the_org_it_names(tmp_path: Path) -> None:
    assert read_back(written(tmp_path), snapshot=SNAPSHOT).plan.org == "acme"


@pytest.mark.parametrize("org", [None, "", 7], ids=["none", "empty", "a number"])
def test_a_plan_that_doesnt_name_its_org_is_refused(tmp_path: Path, org: object) -> None:
    with pytest.raises(BootstrapError, match="doesn't name its org"):
        read_back(written(tmp_path, org=org), snapshot=SNAPSHOT)


def test_an_operation_its_type_cant_read_back_is_refused(tmp_path: Path) -> None:
    path = written(tmp_path)
    result = json.loads(path.read_text(encoding="utf-8"))
    result["operations"][0]["target"]["org"] = "other"
    path.write_text(json.dumps(result), encoding="utf-8")
    with pytest.raises(BootstrapError, match=r"operation 1: .*other"):
        read_back(path, snapshot=SNAPSHOT)


@pytest.mark.parametrize(
    ("operations", "says"),
    [
        ([{"id": 2}], "ids"),
        ([{"id": 1, "op": "create", "target": {"kind": "secret"}, "verify": True}], "secret"),
        ([{"id": 1}], "verifies"),
        ([{"id": 1, "verify": "yes"}], "verifies"),
        ([{"id": 1, "needs": [1]}], "needs"),
    ],
    ids=[
        "ids out of order",
        "a type it doesn't know",
        "no verify",
        "a verify that isn't true or false",
        "a need not before it",
    ],
)
def test_operations_that_arent_a_plan_are_refused(
    tmp_path: Path, operations: list[dict[str, Any]], says: str
) -> None:
    base: dict[str, Any] = {"op": "update", "target": {"kind": LAMP}, "needs": []}
    shaped = [base | each for each in operations]
    with pytest.raises(BootstrapError, match=says):
        read_back(written(tmp_path, operations=shaped), snapshot=SNAPSHOT)


def test_a_file_that_isnt_json_is_refused(tmp_path: Path) -> None:
    path = tmp_path / "plan.json"
    path.write_text("{", encoding="utf-8")
    with pytest.raises(BootstrapError, match="isn't JSON"):
        read_back(path, snapshot=SNAPSHOT)


def test_a_preview_whose_reasons_arent_listed_is_refused_saying_so(tmp_path: Path) -> None:
    with pytest.raises(BootstrapError, match="none listed"):
        read_back(written(tmp_path, preview="raw_token"), snapshot=SNAPSHOT)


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
        read_back(written(tmp_path, **changed), snapshot=SNAPSHOT)


NEEDS_EARLIER = "operation 2: needs only the ids of operations before it"
COUNTS_UP = "operation 2: a plan's ids count up from 1"
WRITTEN_WRONG: list[tuple[Callable[[dict[str, Any]], object], str]] = [
    (lambda op: op.update(needs=[True]), NEEDS_EARLIER),
    (lambda op: op.update(needs=[0]), NEEDS_EARLIER),
    (lambda op: op.update(id=1), COUNTS_UP),
    (lambda op: op.update(id=None), COUNTS_UP),
    (lambda op: op.pop("id"), COUNTS_UP),
]


@pytest.mark.parametrize(
    ("change", "says"),
    WRITTEN_WRONG,
    ids=["a need written as true", "a need of 0", "a repeated id", "a null id", "no id"],
)
def test_an_operation_written_wrong_is_refused_saying_why(
    tmp_path: Path, change: Callable[[dict[str, Any]], object], says: str
) -> None:
    path = rewritten(written(tmp_path), lambda result: change(result["operations"][1]))
    with pytest.raises(BootstrapError, match=says):
        read_back(path, snapshot=SNAPSHOT)


def test_a_plan_planned_against_github_with_no_preview_reads_back_for_github(
    tmp_path: Path,
) -> None:
    read = read_back(written(tmp_path, preview=[], snapshot=None), snapshot=None)
    assert read.plan == Plan("acme", OPERATIONS)


def test_a_plan_made_against_a_live_state_file_isnt_applied_to_github(tmp_path: Path) -> None:
    with pytest.raises(BootstrapError, match="planned against another live state"):
        read_back(written(tmp_path, preview=[]), snapshot=None)
