"""The org over GitHub's API: its plan as GitHub names it, and a failed read a `ReadError`."""

import pytest

from treepos.adapters.github_api.api import ApiError
from treepos.adapters.github_api.organization import OrgReader
from treepos.github.organization.model import ADDRESS, Org
from treepos.ports.github import ReadError


class Answers:
    def __init__(self, plan: str | None = None, *, fails: bool = False) -> None:
        self._plan, self._fails = plan, fails

    def plan(self, org: str) -> str | None:
        if self._fails:
            raise ApiError("GitHub answered 502", status=502)
        return self._plan


def test_the_org_is_read_with_its_plan_or_none_where_it_cant_be_seen() -> None:
    assert OrgReader(Answers("free")).read("acme") == {ADDRESS: Org(plan="free")}
    assert OrgReader(Answers()).read("acme") == {ADDRESS: Org(plan=None)}


def test_an_org_that_cant_be_read_is_a_read_error_saying_why() -> None:
    with pytest.raises(ReadError, match="acme can't be read: GitHub answered 502"):
        OrgReader(Answers(fails=True)).read("acme")
