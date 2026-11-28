"""A plan's stamp: its ID, a random UUID drawn afresh by every plan run, which apply's result names
the plan by, and when it was planned, in UTC to the second, for people to read."""

from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import uuid4


@dataclass(frozen=True)
class Stamp:
    plan_id: str
    planned_at: str


def new() -> Stamp:
    return Stamp(str(uuid4()), datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"))
