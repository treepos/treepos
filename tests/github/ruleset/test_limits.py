"""What an org doesn't offer a ruleset: one on a repo that isn't public, on GitHub Free, where its
plan can't be seen, or where the org wasn't read."""

import pytest

from treepos.core.codes import Code
from treepos.framework.object_type import Seen
from treepos.github.organization.model import ADDRESS, Org
from treepos.github.ruleset.limits import limits
from treepos.github.ruleset.model import Ruleset
from treepos.github.type_names import ORGANIZATION

PRIVATE = Ruleset("api", "treepos branch: main", public=False)


def on(plan: str | None) -> Seen:
    return {ORGANIZATION: {ADDRESS: Org(plan=plan)}}


def test_one_on_a_public_repo_is_offered_on_any_plan() -> None:
    assert limits(Ruleset("api", "treepos branch: main"), on("free")) == ()


def test_one_on_a_repo_that_isnt_public_is_offered_on_a_paid_plan() -> None:
    assert limits(PRIVATE, on("team")) == ()


@pytest.mark.parametrize(
    ("live", "problem"),
    [
        (on("free"), "a repo that isn't public can't have rulesets on GitHub Free: make it public"),
        (on(None), "the account reading can't see its plan"),
        ({}, "the org wasn't read"),
    ],
    ids=["free", "unseen", "unread"],
)
def test_one_on_a_repo_that_isnt_public_is_refused_where_no_paid_plan_is_seen(
    live: Seen, problem: str
) -> None:
    [notice] = limits(PRIVATE, live)
    assert notice.code == Code.PLAN_LIMITATION
    assert notice.params["name"] == "api: treepos branch: main"
    assert str(notice.params["problem"]).endswith(problem)
