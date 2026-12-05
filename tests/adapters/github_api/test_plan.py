"""The org's plan over GitHub's API: a failed read is a `ReadError`, never a plan."""

import pytest

from treepos.adapters.github_api.api import ApiError
from treepos.adapters.github_api.plan import PlanReader
from treepos.ports.github import ReadError


class Answers:
    def __init__(self, plan: str | None = None, *, fails: bool = False) -> None:
        self._plan, self._fails = plan, fails

    def plan(self, org: str) -> str | None:
        if self._fails:
            raise ApiError("GitHub answered 502", status=502)
        return self._plan


def test_the_plan_is_as_github_names_it_or_none_where_it_cant_be_seen() -> None:
    assert (PlanReader(Answers("free")).plan("acme"), PlanReader(Answers()).plan("acme")) == (
        "free",
        None,
    )


def test_a_plan_that_cant_be_read_is_a_read_error_saying_why() -> None:
    with pytest.raises(ReadError, match="acme's plan can't be read: GitHub answered 502"):
        PlanReader(Answers(fails=True)).plan("acme")
