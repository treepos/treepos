"""A plan's stamp: a fresh random ID for every plan run, and when it was planned."""

import re
from uuid import UUID

from treepos.pipeline.plan.stamp import new


def test_each_plan_run_draws_a_random_uuid_of_its_own() -> None:
    first, second = new(), new()
    assert UUID(first.plan_id).version == 4
    assert first.plan_id != second.plan_id


def test_it_says_when_it_was_planned_in_utc_to_the_second() -> None:
    assert re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ", new().planned_at)
