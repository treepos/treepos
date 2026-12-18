"""Apply: each operation in the plan's order, as `verify` found it, then written.

Run over a toy type, boxes each holding a value, whose writer refuses a value a test marks
refused, as GitHub refuses a write; how a real type's writes reach GitHub is its adapter's test.
"""

from collections.abc import Mapping
from dataclasses import dataclass

from tests.support.toy_type import RUN, toy_type

from treepos.core.codes import Code
from treepos.core.outcome import Outcome
from treepos.phases.apply.runner import Applied, Status, apply
from treepos.phases.reconcile.plan import Plan, Planned
from treepos.phases.verify.runner import Verified, verify
from treepos.ports.github import Reader, ReadError, WriteRefused

ACME = RUN.root
BOX = "box"
REFUSED = "refused"


@dataclass(frozen=True)
class Put:
    """A box given `value`, expecting it to hold `expect`, or to be absent."""

    name: str
    value: str
    expect: str | None = None


@dataclass(frozen=True)
class Drop:
    """A box taken away, expecting it to hold `expect`."""

    name: str
    expect: str


type BoxOperation = Put | Drop


def _unmet(operation: BoxOperation, live: Mapping[str, str]) -> str | None:
    seen = live.get(operation.name)
    return None if seen == operation.expect else f"{operation.name} holds {seen}"


BOX_TYPE = toy_type(BOX, address=str, diff=lambda desired, live: (), unmet=_unmet)


class Boxes:
    """The org's boxes, read and written, refusing a box given `REFUSED`."""

    def __init__(self, **boxes: str) -> None:
        self.boxes = dict(boxes)

    def read(self, org: str) -> Mapping[str, str]:
        return dict(self.boxes)

    def run(self, org: str, operation: BoxOperation) -> None:
        if isinstance(operation, Drop):
            del self.boxes[operation.name]
        elif operation.value == REFUSED:
            raise WriteRefused("GitHub won't")
        else:
            self.boxes[operation.name] = operation.value


def plan_for(*operations: BoxOperation, needs: Mapping[int, tuple[int, ...]] | None = None) -> Plan:
    steps = tuple(
        Planned(BOX, op, needs=(needs or {}).get(i, ())) for i, op in enumerate(operations)
    )
    return Plan("acme", steps)


def run(boxes: Boxes, plan: Plan, reader: Reader[str] | None = None) -> Outcome[Applied]:
    """`plan` verified against `reader`, or the boxes, then applied to the boxes."""
    verified = verify(plan, {BOX: BOX_TYPE}, {BOX: reader or boxes})
    return apply(plan, verified, {BOX: boxes}, run=RUN)


def statuses(outcome: Outcome[Applied]) -> list[Status]:
    return [step.status for step in outcome.value.steps]


def test_each_operation_is_written_in_order() -> None:
    boxes = Boxes()
    outcome = run(boxes, plan_for(Put("a", "1"), Put("b", "2")))
    assert statuses(outcome) == [Status.APPLIED, Status.APPLIED]
    assert (outcome.findings, outcome.value.complete) == ((), True)
    assert list(boxes.boxes) == ["a", "b"]


def test_an_operation_whose_precondition_changed_is_skipped_and_reported() -> None:
    boxes = Boxes(a="1")
    outcome = run(boxes, plan_for(Put("a", "2", expect="0")))
    assert statuses(outcome) == [Status.SKIPPED]
    [finding] = outcome.findings
    assert (finding.code, finding.node) == (Code.PRECONDITION_FAILED, ACME)
    assert finding.params == {"operation": "1", "reason": "a holds 1"}  # what the type says
    assert outcome.value.steps[0].reason == "a holds 1"
    assert boxes.boxes == {"a": "1"}


def test_a_write_github_refuses_fails_is_reported_and_the_rest_still_run() -> None:
    boxes = Boxes()
    outcome = run(boxes, plan_for(Put("a", REFUSED), Put("b", "1")))
    assert statuses(outcome) == [Status.FAILED, Status.APPLIED]
    [finding] = outcome.findings
    assert (finding.code, finding.params) == (
        Code.APPLY_ERROR,
        {"operation": "1", "reason": "GitHub won't"},
    )
    assert outcome.value.complete is False


def test_an_operation_whose_needs_werent_applied_is_skipped() -> None:
    boxes = Boxes()
    outcome = run(boxes, plan_for(Put("a", REFUSED), Put("b", "1"), needs={1: (0,)}))
    assert statuses(outcome) == [Status.FAILED, Status.SKIPPED]
    assert outcome.value.steps[1].reason == "operation 1, which it needs, wasn't applied"
    assert "b" not in boxes.boxes


class OutageOnce:
    """A reader whose first read fails, as one page GitHub couldn't serve would."""

    def __init__(self, boxes: Boxes) -> None:
        self.boxes, self.failed = boxes, False

    def read(self, org: str) -> Mapping[str, str]:
        if not self.failed:
            self.failed = True
            raise ReadError("GitHub answered 503")
        return self.boxes.read(org)


def test_no_operation_of_a_type_whose_live_state_cant_be_read_is_written() -> None:
    boxes = Boxes(a="1")
    outcome = run(boxes, plan_for(Drop("a", expect="1"), Put("b", "1")), reader=OutageOnce(boxes))
    assert statuses(outcome) == [Status.SKIPPED, Status.SKIPPED]
    assert outcome.value.steps[0].reason == "live state couldn't be read: GitHub answered 503"
    assert outcome.findings == ()
    assert boxes.boxes == {"a": "1"}


def test_skipping_carries_down_a_chain_and_leaves_what_doesnt_depend_on_it() -> None:
    boxes = Boxes()
    refused, b, c, d = Put("a", REFUSED), Put("b", "1"), Put("c", "1"), Put("d", "1")
    outcome = run(boxes, plan_for(refused, b, c, d, needs={1: (0,), 3: (1, 2)}))
    assert statuses(outcome) == [Status.FAILED, Status.SKIPPED, Status.APPLIED, Status.SKIPPED]
    assert outcome.value.steps[3].reason == "operation 2, which it needs, wasn't applied"


def test_an_apply_finding_is_about_the_runs_root() -> None:
    boxes = Boxes(a="1")
    removal = Plan("acme", (Planned(BOX, Drop("a", expect="0")),))
    outcome = run(boxes, removal)
    assert [(f.code, f.node) for f in outcome.findings] == [(Code.PRECONDITION_FAILED, ACME)]


def test_a_plan_applied_twice_writes_nothing_the_second_time() -> None:
    boxes = Boxes(a="1")
    plan = plan_for(Put("b", "1"), Drop("a", expect="1"))
    run(boxes, plan)
    after = dict(boxes.boxes)
    again = run(boxes, plan)
    assert statuses(again) == [Status.SKIPPED, Status.SKIPPED]
    assert boxes.boxes == after


def test_an_operation_the_plan_doesnt_verify_is_written_unchecked() -> None:
    boxes = Boxes(a="1")
    unchecked = Plan("acme", (Planned(BOX, Put("a", "2", expect="0"), verified=False),))
    assert statuses(run(boxes, unchecked)) == [Status.APPLIED]
    assert boxes.boxes == {"a": "2"}


def test_one_skipped_for_what_it_needs_isnt_reported_as_changed_too() -> None:
    boxes = Boxes(b="9")
    plan = plan_for(Put("a", REFUSED), Put("b", "1", expect="0"), needs={1: (0,)})
    outcome = run(boxes, plan)
    assert statuses(outcome) == [Status.FAILED, Status.SKIPPED]
    assert [f.code for f in outcome.findings] == [Code.APPLY_ERROR]


def test_with_nothing_verified_each_operation_is_written_as_planned() -> None:
    boxes = Boxes(a="1")
    plan = plan_for(Put("a", "2", expect="0"))
    outcome = apply(plan, Verified.unchecked(plan), {BOX: boxes}, run=RUN)
    assert statuses(outcome) == [Status.APPLIED]
    assert boxes.boxes == {"a": "2"}
