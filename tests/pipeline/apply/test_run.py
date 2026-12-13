"""Running `apply`: a plan applied to the live-state file it was made from, then planned again."""

import json
from pathlib import Path
from typing import Any

import pytest
from tests.support.github_state import OWNER, live_state, settled_github
from tests.support.memory_live import signed_in_as
from tests.support.plans import edited_plan, operation, planned, statuses
from tests.support.repo import TREE_ID
from tests.support.runner_repo import RunnerRepo, acme, runner_repo
from tests.support.walk import written

from treepos.adapters.memory_github.store import MemoryGitHub
from treepos.core.codes import Code
from treepos.github.org_member.model import OrgMember
from treepos.pipeline.apply.result import apply_result
from treepos.pipeline.apply.run import run_apply
from treepos.pipeline.credential import TokenVariable, fine_grained_pat
from treepos.pipeline.errors import BootstrapError, Instead
from treepos.pipeline.live import LiveGitHub, LiveStateFile
from treepos.pipeline.plan.result import plan_result
from treepos.pipeline.plan.run import run_plan
from treepos.pipeline.services import Services
from treepos.ports.sign_in import Account

TEAMS = [
    written("team", "devs", github={"name": "devs", "parent": "Platform"}),
    written(
        "team", "platform", github={"name": "Platform", "privacy": "closed"}, previously=["eng"]
    ),
]
LIVE = live_state(
    acme={
        "members": [OWNER],
        "teams": [{"name": "eng", "privacy": "closed"}, {"name": "legacy", "privacy": "secret"}],
    }
)


def repo(tmp_path: Path) -> RunnerRepo:
    return runner_repo(tmp_path, org=acme(teams=TEAMS), live=LIVE)


def plan(made: RunnerRepo) -> Any:
    """Plan, write the plan to where `apply` reads it, and return it."""
    result = plan_result(run_plan(made.top, tree_id=TREE_ID, live=LiveStateFile(made.live)))
    made.plan.write_text(json.dumps(result), encoding="utf-8")
    return result


def apply(made: RunnerRepo) -> Any:
    return run_apply(made.plan, top=made.top, tree_id=TREE_ID, live=LiveStateFile(made.live))


def test_a_plan_applied_twice_is_refused_the_second_time_as_its_state_has_moved_on(
    tmp_path: Path,
) -> None:
    made = repo(tmp_path)
    plan(made)
    apply(made)
    with pytest.raises(BootstrapError, match="another live state"):
        apply(made)


def test_a_change_since_the_plan_is_skipped_and_the_rest_applied(tmp_path: Path) -> None:
    made = repo(tmp_path)
    plan(made)
    changed = edited_plan(  # as if legacy changed since
        made.plan,
        lambda result: operation(result, "delete", "team", "legacy")["preconditions"].update(
            privacy="closed"
        ),
    )
    legacy = operation(changed, "delete", "team", "legacy")
    run = apply(made)
    done = statuses(apply_result(run))
    assert (done.pop(legacy["id"]), set(done.values())) == ("skipped", {"applied"})
    assert Code.PRECONDITION_FAILED in {f.code for f in run.findings}


def test_a_refused_plan_leaves_the_live_state_as_it_was(tmp_path: Path) -> None:
    made = repo(tmp_path)
    plan(made)
    made.live.write_text(LIVE + "# edited since\n", encoding="utf-8")
    before = made.live.read_bytes()
    with pytest.raises(BootstrapError):
        apply(made)
    assert made.live.read_bytes() == before


def test_a_plan_that_changes_nothing_leaves_the_live_state_as_it_was(tmp_path: Path) -> None:
    made = repo(tmp_path)
    plan(made)
    edited_plan(made.plan, lambda result: result.update(operations=[]))
    before = made.live.read_bytes()
    assert apply(made).applied.complete
    assert made.live.read_bytes() == before


def test_a_top_file_with_no_org_is_a_bootstrap_error_saying_why(tmp_path: Path) -> None:
    made = repo(tmp_path)
    plan(made)
    made.top.write_text("kind: organization\nspec: [", encoding="utf-8")
    with pytest.raises(BootstrapError, match="doesn't hold an org that can be read"):
        apply(made)


PAT = fine_grained_pat("treepos-bot", ["KEY"])


@pytest.mark.parametrize(
    ("live", "says", "instead"),
    [
        (LiveGitHub(TokenVariable("KEY")), "never a raw token", None),
        (LiveGitHub(), "the run is given none", Instead.RUNNER_CREDENTIAL),
    ],
    ids=["a raw token", "no credential"],
)
def test_applying_to_github_is_refused_before_signing_in_without_what_it_needs(
    tmp_path: Path, live: LiveGitHub, says: str, instead: Instead | None
) -> None:
    made = runner_repo(tmp_path)
    with pytest.raises(BootstrapError, match=says) as raised:
        run_apply(made.plan, top=made.top, tree_id=TREE_ID, live=live)
    assert raised.value.instead is instead


BOT = Account(99, "treepos-bot")


def github_with_bot() -> MemoryGitHub:
    github = settled_github("acme")
    github.seed_members("acme", [OrgMember(1, "owner"), OrgMember(BOT.id, "member")])
    return github


def signing_in(tmp_path: Path) -> RunnerRepo:
    """The runner repo declaring a team, planned and applied signed in with the runner's
    credential."""
    devs = written("team", "devs", github={"name": "devs"})
    return runner_repo(tmp_path, org=acme(teams=[devs]))


def plan_against(made: RunnerRepo, services: Services) -> Any:
    """Plan against GitHub, write the plan to where `apply` reads it, and return it."""
    result = plan_result(
        run_plan(made.top, tree_id=TREE_ID, live=LiveGitHub(PAT), services=services)
    )
    made.plan.write_text(json.dumps(result), encoding="utf-8")
    return result


def test_a_plan_made_against_github_is_applied_to_it_as_the_runners_account(
    tmp_path: Path,
) -> None:
    made = signing_in(tmp_path)
    services = signed_in_as(github_with_bot(), BOT)
    assert plan_against(made, services)["operations"] != []
    run = run_apply(
        made.plan, top=made.top, tree_id=TREE_ID, live=LiveGitHub(PAT), services=services
    )
    assert (run.applied.complete, run.identity) == (True, BOT)
    assert plan_against(made, services)["operations"] == []


def test_a_plan_made_as_another_account_is_refused_before_anything_is_written(
    tmp_path: Path,
) -> None:
    made = signing_in(tmp_path)
    github = github_with_bot()
    assert ("create", "team") in planned(plan_against(made, signed_in_as(github, BOT)))
    other = signed_in_as(github, Account(98, "someone-else"))
    with pytest.raises(BootstrapError, match="planned as account 99"):
        run_apply(made.plan, top=made.top, tree_id=TREE_ID, live=LiveGitHub(PAT), services=other)
    assert github.teams("acme") == {}  # the team the plan creates isn't there


def test_an_orgs_settings_planned_against_github_are_applied_as_the_runners_account(
    tmp_path: Path,
) -> None:
    made = signing_in(tmp_path)
    github = MemoryGitHub(orgs=["acme"])  # as GitHub makes an org, unsettled
    github.seed_members("acme", [OrgMember(1, "owner"), OrgMember(BOT.id, "member")])
    services = signed_in_as(github, BOT)
    assert ("update", "organization") in planned(plan_against(made, services))
    run = run_apply(
        made.plan, top=made.top, tree_id=TREE_ID, live=LiveGitHub(PAT), services=services
    )
    assert run.applied.complete is True
    assert github.settings("acme")["default_repository_permission"] == "none"
