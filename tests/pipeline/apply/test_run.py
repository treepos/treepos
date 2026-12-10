"""Running `apply`: a plan applied to the live-state file it was made from, then planned again."""

import json
from pathlib import Path
from typing import Any

import pytest
from tests.support.github_state import OWNER, live_state, settled_github
from tests.support.memory_live import signed_in_as
from tests.support.plans import edited_plan, operation, planned, statuses
from tests.support.runner import pat, runner
from tests.support.runner_repo import ORG_REF, RunnerRepo, acme, runner_repo
from tests.support.walk import written

from treepos.adapters.github_api.api.account import Account
from treepos.adapters.memory_github.store import MemoryGitHub
from treepos.core.codes import Code
from treepos.github.org_member.model import OrgMember
from treepos.pipeline.apply.result import apply_result
from treepos.pipeline.apply.run import run_apply
from treepos.pipeline.errors import BootstrapError
from treepos.pipeline.live import LiveGitHub, LiveStateFile
from treepos.pipeline.plan.result import plan_result
from treepos.pipeline.plan.run import run_plan
from treepos.pipeline.services import Services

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
    result = plan_result(run_plan(made.runner, live=LiveStateFile(made.live)))
    made.plan.write_text(json.dumps(result), encoding="utf-8")
    return result


def apply(made: RunnerRepo) -> Any:
    return run_apply(made.plan, runner=made.runner, live=LiveStateFile(made.live))


def test_the_result_says_each_operations_status_and_whether_all_applied(tmp_path: Path) -> None:
    made = repo(tmp_path)
    plan_made = plan(made)
    result: Any = apply_result(apply(made))
    assert (result["command"], result["ok"], result["complete"]) == ("apply", True, True)
    assert result["plan_id"] == plan_made["plan_id"]
    assert set(statuses(result)) == {op["id"] for op in plan_made["operations"]}
    assert [(op["status"], op["reason"]) for op in result["operations"]] == [
        ("applied", None)
    ] * len(plan_made["operations"])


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


def test_a_runner_with_no_org_is_a_bootstrap_error_saying_why(tmp_path: Path) -> None:
    made = repo(tmp_path)
    plan(made)
    (made.folder / "org.yaml").write_text("kind: organization\nspec: [", encoding="utf-8")
    with pytest.raises(BootstrapError, match="runner object can't be read"):
        apply(made)


PAT = pat("bot", "KEY")


@pytest.mark.parametrize(
    ("live", "credential", "says"),
    [
        (LiveGitHub("env:KEY"), PAT, "never a token"),
        (LiveGitHub("runner"), None, "credential, which it doesn't declare"),
    ],
    ids=["a raw token", "no credential"],
)
def test_applying_to_github_is_refused_before_signing_in_without_what_it_needs(
    tmp_path: Path, live: LiveGitHub, credential: Any, says: str
) -> None:
    made = runner_repo(tmp_path, runner=runner(acme(), credential=credential))
    with pytest.raises(BootstrapError, match=says):
        run_apply(made.plan, runner=made.runner, live=live)


BOT = Account(99, "treepos-bot")


def github_with_bot() -> MemoryGitHub:
    github = settled_github("acme")
    github.seed_members("acme", [OrgMember(1, "owner"), OrgMember(BOT.id, "member")])
    return github


def signing_in(tmp_path: Path) -> RunnerRepo:
    """The runner repo declaring a team, whose runner signs in with a credential."""
    devs = written("team", "devs", github={"name": "devs"})
    return runner_repo(tmp_path, org=acme(teams=[devs]), runner=runner(ORG_REF, credential=PAT))


def plan_against(made: RunnerRepo, services: Services) -> Any:
    """Plan against GitHub, write the plan to where `apply` reads it, and return it."""
    result = plan_result(run_plan(made.runner, live=LiveGitHub("runner"), services=services))
    made.plan.write_text(json.dumps(result), encoding="utf-8")
    return result


def test_a_plan_made_against_github_is_applied_to_it_as_the_runners_account(
    tmp_path: Path,
) -> None:
    made = signing_in(tmp_path)
    services = signed_in_as(github_with_bot(), BOT)
    assert plan_against(made, services)["operations"] != []
    run = run_apply(made.plan, runner=made.runner, live=LiveGitHub("runner"), services=services)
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
        run_apply(made.plan, runner=made.runner, live=LiveGitHub("runner"), services=other)
    assert github.teams("acme") == {}  # the team the plan creates isn't there


def test_an_orgs_settings_planned_against_github_are_applied_as_the_runners_account(
    tmp_path: Path,
) -> None:
    made = signing_in(tmp_path)
    github = MemoryGitHub(orgs=["acme"])  # as GitHub makes an org, unsettled
    github.seed_members("acme", [OrgMember(1, "owner"), OrgMember(BOT.id, "member")])
    services = signed_in_as(github, BOT)
    assert ("update", "organization") in planned(plan_against(made, services))
    run = run_apply(made.plan, runner=made.runner, live=LiveGitHub("runner"), services=services)
    assert run.applied.complete is True
    assert github.settings("acme")["default_repository_permission"] == "none"
