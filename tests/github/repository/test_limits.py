"""What an org doesn't offer a repo: a wiki or auto-merge on one that isn't public, on GitHub
Free, where its plan can't be seen, or where the org wasn't read."""

from dataclasses import replace

import pytest

from treepos.core.codes import Code
from treepos.framework.object_type import Seen
from treepos.github.organization.model import ADDRESS, Org
from treepos.github.organization.type_name import TYPE_NAME as ORGANIZATION
from treepos.github.repository.limits import limits
from treepos.github.repository.model import Repo
from treepos.github.repository.provider import ProviderSettings

WANTED = ProviderSettings(has_wiki=True, allow_auto_merge=True, delete_branch_on_merge=True)
PRIVATE = Repo("api", "private", provider=WANTED)


def on(plan: str | None) -> Seen:
    """What's live where the org is on `plan`, none where it can't be seen."""
    return {ORGANIZATION: {ADDRESS: Org(plan=plan)}}


def test_a_private_repo_on_github_free_is_refused_for_each_of_its_wiki_and_auto_merge() -> None:
    notices = limits(PRIVATE, on("free"))
    assert [n.code for n in notices] == [Code.PLAN_LIMITATION, Code.PLAN_LIMITATION]
    assert [(n.params["type"], n.params["name"]) for n in notices] == [("repo", "api")] * 2
    assert notices[0].params["problem"] == (
        "a repo that isn't public can't have a wiki on GitHub Free: make it public, or leave"
        " has_wiki out"
    )
    assert "allow_auto_merge" in notices[1].params["problem"]


@pytest.mark.parametrize(
    ("live", "why"),
    [
        (on(None), "the account reading can't see its plan"),
        ({}, "the org wasn't read"),
    ],
)
def test_a_plan_that_isnt_known_can_be_told_to_offer_neither(live: Seen, why: str) -> None:
    notices = limits(PRIVATE, live)
    assert notices[1].params["problem"].endswith(f"only on a paid plan, and {why}")


@pytest.mark.parametrize(
    ("repo", "live"),
    [
        (replace(PRIVATE, visibility="public"), on("free")),  # a public repo needs no plan
        (replace(PRIVATE, visibility="public"), {}),
        (PRIVATE, on("team")),
        (PRIVATE, on("enterprise")),
        (replace(PRIVATE, provider=ProviderSettings(has_wiki=False)), on("free")),  # turned off
        (replace(PRIVATE, provider=ProviderSettings()), on(None)),  # left as GitHub has it
    ],
)
def test_what_the_org_offers_or_doesnt_need_is_refused_nothing(repo: Repo, live: Seen) -> None:
    assert limits(repo, live) == ()
