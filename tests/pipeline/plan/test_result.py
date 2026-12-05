"""The plan's result: the header, then the plan in the plan format, each operation described."""

import pytest
from tests.support.toy_type import toy_type

from treepos.core.codes import Code
from treepos.core.findings import Finding
from treepos.core.paths import NodePath
from treepos.framework.described import Described
from treepos.framework.object_type import ObjectType
from treepos.github.team.model import Team
from treepos.github.team.operations import CreateTeam, DeleteTeam
from treepos.github.team.type_name import TYPE_NAME
from treepos.phases.reconcile.plan import Plan, Planned
from treepos.pipeline.plan.result import plan_result
from treepos.pipeline.plan.run import PlanRun
from treepos.pipeline.plan.stamp import Stamp

ACME = NodePath(("acme",))
CREATE = Planned(TYPE_NAME, CreateTeam(Team(name="devs", privacy="closed")), ACME)
DELETE = Planned(
    TYPE_NAME,
    DeleteTeam("old", expect={"id": 2, "name": "old", "privacy": "secret", "parent": None}),
    None,
    needs=(0,),
)


def test_the_plan_is_named_by_its_runs_id_and_says_when_it_was_planned() -> None:
    stamp = Stamp("0f8e2b7c-5d1a-4c3e-9b6f-2a7d4e8c1b90", "2026-11-11T07:37:12Z")
    result = plan_result(PlanRun((), Plan("acme", ()), (), stamp=stamp))
    assert (result["plan_id"], result["planned_at"]) == (stamp.plan_id, stamp.planned_at)


def test_each_operation_is_described_with_its_id_and_the_ids_it_needs() -> None:
    result = plan_result(PlanRun((), Plan("acme", (CREATE, DELETE)), ("sources",)))
    assert result["operations"] == [
        {
            "id": 1,
            "op": "create",
            "target": {"kind": "team", "org": "acme", "name": "devs"},
            "preconditions": {"absent": True},
            "changes": {"privacy": "closed", "parent": None},
            "needs": [],
        },
        {
            "id": 2,
            "op": "delete",
            "target": {"kind": "team", "team_id": 2, "slug": "old"},
            "preconditions": {"name": "old", "privacy": "secret", "parent": None},
            "changes": {},
            "needs": [1],
        },
    ]


def test_the_result_starts_with_the_header_and_names_the_sources_read() -> None:
    run = PlanRun((), Plan("acme", ()), ("sources",), (("acme-runner", "/work/acme-runner"),))
    result = plan_result(run)
    assert (result["command"], result["sources"]) == (
        "plan",
        [{"key": "acme-runner", "path": "/work/acme-runner"}],
    )


def test_a_preview_is_never_applicable() -> None:
    assert plan_result(PlanRun((), Plan("acme", ()), ("sources",)))["applicable"] is False


def test_a_plan_is_applicable_with_nodes_held() -> None:
    holds = Finding(Code.UNKNOWN_FIELD, ACME, {"kind": "team"})
    plan = Plan("acme", (), {ACME: (Code.UNKNOWN_FIELD,)})
    assert plan_result(PlanRun((holds,), plan, ()))["applicable"] is True


def test_a_plan_is_not_applicable_once_an_error_stops_the_run() -> None:
    stops = Finding(Code.RUNNER_OBJECT_INVALID, NodePath(), {"problem": "x"})
    assert plan_result(PlanRun((stops,), Plan("acme", ()), ()))["applicable"] is False


def test_held_nodes_are_listed_with_the_codes_that_hold_them() -> None:
    plan = Plan("acme", (), {ACME: (Code.UNKNOWN_FIELD,)})
    assert plan_result(PlanRun((), plan, ()))["held"] == [
        {"node": "acme", "codes": ["unknown_field"]}
    ]


def test_with_no_plan_there_is_nothing_to_apply() -> None:
    result = plan_result(PlanRun((), None, ()))
    assert (result["applicable"], result["operations"]) == (False, [])


def test_with_no_plan_the_nodes_held_are_still_listed() -> None:
    broken = Finding(Code.RENDER_ERROR, ACME, {"problem": "x"})
    assert plan_result(PlanRun((broken,), None, ()))["held"] == [
        {"node": "acme", "codes": ["render_error"]}
    ]


def test_the_plan_names_the_live_state_snapshot_it_was_made_against() -> None:
    run = PlanRun((), Plan("acme", ()), ("sources",), snapshot="sha256:abc")
    assert plan_result(run)["snapshot"] == "sha256:abc"


def _nothing(desired: str, live: str | None) -> tuple[str, ...]:
    return ()


def labelled(name: str, kind: str) -> ObjectType[str, str]:
    """A toy type `name`, which describes each operation as made on a `kind`."""

    def describe(operation: str, org: str) -> Described:
        return Described("make", {"kind": kind}, {}, {})

    return toy_type(name, address=str, diff=_nothing, describe=describe)


def test_an_operation_its_type_describes_as_its_own_kind_is_written() -> None:
    run = PlanRun((), Plan("acme", (Planned("widget", "w", ACME),)), ())
    assert plan_result(run, types={"widget": labelled("widget", "widget")})["operations"] == [
        {
            "id": 1,
            "op": "make",
            "target": {"kind": "widget"},
            "preconditions": {},
            "changes": {},
            "needs": [],
        }
    ]


def test_an_operation_its_type_describes_as_another_kind_is_a_bug_that_stops_the_result() -> None:
    run = PlanRun((), Plan("acme", (Planned("widget", "w", ACME),)), ())
    with pytest.raises(ValueError, match="a widget operation is described as a gadget"):
        plan_result(run, types={"widget": labelled("widget", "gadget")})
