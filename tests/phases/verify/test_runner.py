"""Verify: one read of each type a plan's operations are of, and each operation the plan marks
verified checked against it, before apply writes anything.

Run over a toy type, boxes each holding a value, its precondition the value the plan saw.
"""

from collections.abc import Mapping
from dataclasses import dataclass

from tests.support.toy_type import toy_type

from treepos.phases.reconcile.plan import Plan, Planned
from treepos.phases.verify.runner import Refusal, Verified, verify
from treepos.ports.github import ReadError

BOX = "box"


@dataclass(frozen=True)
class Put:
    name: str
    expect: str | None = None  # what the plan saw it hold, or none


def _unmet(operation: Put, live: Mapping[str, str]) -> str | None:
    seen = live.get(operation.name)
    return None if seen == operation.expect else f"{operation.name} holds {seen}"


BOX_TYPE = toy_type(BOX, address=str, diff=lambda desired, live: (), unmet=_unmet)


class Counted:
    """The org's boxes, counting each read, or failing every one where `down`."""

    def __init__(self, down: bool = False, **boxes: str) -> None:
        self.boxes, self.down, self.reads = boxes, down, 0

    def read(self, org: str) -> Mapping[str, str]:
        self.reads += 1
        if self.down:
            raise ReadError("GitHub answered 503")
        return dict(self.boxes)


def checked(reader: Counted, *planned: Planned) -> Verified:
    return verify(Plan("acme", planned), {BOX: BOX_TYPE}, {BOX: reader})


def test_each_type_is_read_once_however_many_operations_it_has() -> None:
    reader = Counted(a="1", b="2")
    found = checked(reader, *(Planned(BOX, Put(n, v)) for n, v in [("a", "1"), ("b", "2")] * 5))
    assert reader.reads == 1
    assert found.refusals == (None,) * 10


def test_an_operation_whose_starting_state_changed_is_refused_as_changed() -> None:
    found = checked(Counted(a="9"), Planned(BOX, Put("a", "1")))
    assert found.refusals == (Refusal("a holds 9", changed=True),)


def test_an_operation_the_plan_doesnt_verify_isnt_checked() -> None:
    found = checked(Counted(a="9"), Planned(BOX, Put("a", "1"), verified=False))
    assert found.refusals == (None,)


def test_a_verified_operation_of_a_type_that_cant_be_read_is_refused_not_as_changed() -> None:
    plan = (Planned(BOX, Put("a")), Planned(BOX, Put("b"), verified=False))
    found = checked(Counted(down=True), *plan)
    refused = Refusal("live state couldn't be read: GitHub answered 503", changed=False)
    assert found.refusals == (refused, None)


def test_a_type_only_unverified_operations_are_of_isnt_read() -> None:
    reader = Counted(down=True)
    found = checked(reader, Planned(BOX, Put("a"), verified=False))
    assert (found.refusals, reader.reads) == ((None,), 0)


def test_unchecked_refuses_nothing() -> None:
    plan = Plan("acme", (Planned(BOX, Put("a", "1")),))
    assert Verified.unchecked(plan).refusals == (None,)
