"""What an org's plan doesn't offer a repo: a wiki or auto-merge on one that isn't public, on
GitHub Free, or where the plan can't be read."""

from dataclasses import replace

import pytest

from treepos.core.codes import Code
from treepos.core.live import OrgPlan, Unknown
from treepos.github.repository.limits import limits
from treepos.github.repository.model import Repo
from treepos.github.repository.provider import ProviderSettings

WANTED = ProviderSettings(has_wiki=True, allow_auto_merge=True, delete_branch_on_merge=True)
PRIVATE = Repo("api", "private", provider=WANTED)


def test_a_private_repo_on_github_free_has_its_wiki_and_auto_merge_left_out_and_refused() -> None:
    left, notices = limits(PRIVATE, "free")
    assert left == replace(PRIVATE, provider=ProviderSettings(delete_branch_on_merge=True))
    assert [(n.code, n.params["setting"]) for n in notices] == [
        (Code.PLAN_LIMITATION, "has_wiki"),
        (Code.PLAN_LIMITATION, "allow_auto_merge"),
    ]
    assert notices[0].params["problem"] == (
        "a repo that isn't public can't have a wiki on GitHub Free: make it public, or leave"
        " has_wiki out"
    )


def test_a_plan_that_cant_be_read_can_be_told_to_offer_neither() -> None:
    left, notices = limits(PRIVATE, Unknown("the account reading can't see it"))
    assert left.provider == ProviderSettings(delete_branch_on_merge=True)
    assert notices[1].params["problem"] == (
        "a repo that isn't public has auto-merge only on a paid plan, and the org's plan can't be"
        " read: the account reading can't see it"
    )


@pytest.mark.parametrize(
    ("repo", "plan"),
    [
        (replace(PRIVATE, visibility="public"), "free"),  # a public repo needs no plan
        (replace(PRIVATE, visibility="public"), Unknown("x")),
        (PRIVATE, "team"),
        (PRIVATE, "enterprise"),
        (replace(PRIVATE, provider=ProviderSettings(has_wiki=False)), "free"),  # turned off
        (replace(PRIVATE, provider=ProviderSettings()), Unknown("x")),  # left as GitHub has it
    ],
)
def test_what_the_plan_offers_or_doesnt_need_is_kept_as_it_is(repo: Repo, plan: OrgPlan) -> None:
    assert limits(repo, plan) == (repo, ())
