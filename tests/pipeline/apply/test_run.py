"""Running `apply`: a plan applied to the live-state file it was made from, then planned again."""

import json
from pathlib import Path

import pytest
from tests.support.github_state import OWNER, live_state, settled_github
from tests.support.memory_live import signed_in_as
from tests.support.plans import operation, planned

from treepos.adapters.github_api.api import Account
from treepos.adapters.memory_github.store import MemoryGitHub
from treepos.github.org_member.model import OrgMember
from treepos.pipeline.apply.result import apply_result
from treepos.pipeline.apply.run import run_apply
from treepos.pipeline.errors import BootstrapError
from treepos.pipeline.live import LiveGitHub, LiveStateFile
from treepos.pipeline.plan.result import plan_result
from treepos.pipeline.plan.run import run_plan
from treepos.pipeline.services import Services

RUNNER = """kind: runner
handle: acme-runner
spec:
  tree: "812044"
  top: {kind: ref/file, handle: acme, spec: {file: org.yaml}}
"""

ORG = """kind: organization
handle: acme
spec:
  github: {login: acme, owners: [will], members: [will]}
  break_glass: [will]
  people:
    kind: people
    handle: acme-people
    spec:
      accounts:
        - {kind: account, handle: will, spec: {host: github.com, id: 1}}
  teams:
    - {kind: team, handle: devs, spec: {github: {name: devs, parent: Platform}}}
    - kind: team
      handle: platform
      spec: {github: {name: Platform}, previously: [eng]}
"""

LIVE = live_state(
    acme={
        "members": [OWNER],
        "teams": [{"name": "eng", "privacy": "closed"}, {"name": "legacy", "privacy": "secret"}],
    }
)


def repo(tmp_path: Path) -> tuple[Path, Path, Path]:
    """The runner file, the live state and where the plan goes."""
    treepos = tmp_path / "acme-runner" / ".treepos"
    treepos.mkdir(parents=True)
    (treepos / "runner.yaml").write_text(RUNNER, encoding="utf-8")
    (treepos / "org.yaml").write_text(ORG, encoding="utf-8")
    (tmp_path / "github.yaml").write_text(LIVE, encoding="utf-8")
    return treepos / "runner.yaml", tmp_path / "github.yaml", tmp_path / "plan.json"


def plan(runner: Path, live: Path, out: Path) -> list[str]:
    """Plan, write the plan to `out`, and say each operation's op."""
    result = plan_result(run_plan(runner, live=LiveStateFile(live)))
    out.write_text(json.dumps(result), encoding="utf-8")
    return [op["op"] for op in result["operations"]]  # type: ignore[index, union-attr]


def test_a_plan_applied_to_its_live_state_leaves_nothing_to_plan(tmp_path: Path) -> None:
    runner, live, out = repo(tmp_path)
    assert plan(runner, live, out) != []
    run = run_apply(out, runner=runner, live=LiveStateFile(live))
    assert (run.findings, run.applied.complete) == ((), True)
    assert plan(runner, live, out) == []


def test_the_result_says_each_operations_status_and_whether_all_applied(tmp_path: Path) -> None:
    runner, live, out = repo(tmp_path)
    plan(runner, live, out)
    result = apply_result(run_apply(out, runner=runner, live=LiveStateFile(live)))
    assert (result["command"], result["ok"], result["complete"]) == ("apply", True, True)
    assert result["plan_id"] == json.loads(out.read_text(encoding="utf-8"))["plan_id"]
    assert result["operations"] == [
        {"id": 1, "status": "applied", "reason": None},
        {"id": 2, "status": "applied", "reason": None},
        {"id": 3, "status": "applied", "reason": None},
        {"id": 4, "status": "applied", "reason": None},
    ]


def test_a_plan_applied_twice_is_refused_the_second_time_as_its_state_has_moved_on(
    tmp_path: Path,
) -> None:
    runner, live, out = repo(tmp_path)
    plan(runner, live, out)
    run_apply(out, runner=runner, live=LiveStateFile(live))
    with pytest.raises(BootstrapError, match="another live state"):
        run_apply(out, runner=runner, live=LiveStateFile(live))


def test_a_change_since_the_plan_is_skipped_and_the_rest_applied(tmp_path: Path) -> None:
    runner, live, out = repo(tmp_path)
    plan(runner, live, out)
    result = json.loads(out.read_text(encoding="utf-8"))
    legacy = operation(result, "delete", "team", "legacy")
    legacy["preconditions"]["privacy"] = "closed"  # as if legacy changed since
    out.write_text(json.dumps(result), encoding="utf-8")
    run = run_apply(out, runner=runner, live=LiveStateFile(live))
    steps = [step.status.value for step in run.applied.steps]
    at = result["operations"].index(legacy)
    assert (steps.pop(at), set(steps)) == ("skipped", {"applied"})
    assert [f.code.value for f in run.findings] == ["precondition_failed"]


def test_a_refused_plan_leaves_the_live_state_as_it_was(tmp_path: Path) -> None:
    runner, live, out = repo(tmp_path)
    plan(runner, live, out)
    live.write_text(LIVE + "# edited since\n", encoding="utf-8")
    before = live.read_bytes()
    with pytest.raises(BootstrapError):
        run_apply(out, runner=runner, live=LiveStateFile(live))
    assert live.read_bytes() == before


def test_a_plan_that_changes_nothing_leaves_the_live_state_as_it_was(tmp_path: Path) -> None:
    runner, live, out = repo(tmp_path)
    plan(runner, live, out)
    result = json.loads(out.read_text(encoding="utf-8"))
    result["operations"] = []
    out.write_text(json.dumps(result), encoding="utf-8")
    before = live.read_bytes()
    assert run_apply(out, runner=runner, live=LiveStateFile(live)).applied.complete
    assert live.read_bytes() == before


def test_a_runner_with_no_org_is_a_bootstrap_error_saying_why(tmp_path: Path) -> None:
    runner, live, out = repo(tmp_path)
    plan(runner, live, out)
    (runner.parent / "org.yaml").write_text("kind: organization\nspec: [", encoding="utf-8")
    with pytest.raises(BootstrapError, match="runner object can't be read"):
        run_apply(out, runner=runner, live=LiveStateFile(live))


INLINE = (
    "kind: runner\nhandle: acme-runner\nspec:\n  tree: '812044'\n%s  top:"
    " {kind: organization,"
    " handle: acme, spec: {github: {login: acme, owners: [will], members: [will]},"
    " break_glass: [will], people: {kind: people, handle: acme-people, spec:"
    " {accounts: [{kind: account, handle: will,"
    " spec: {host: github.com, id: 1}}]}}}}\n"
)
PAT = (
    "  credential: {kind: credential/fine_grained_pat, spec: {account: bot, keys:"
    " [{from: {kind: runner_secret/environment_secret, spec: {secret: KEY}}}]}}\n"
)


def inline(tmp_path: Path, credential: str = "") -> Path:
    runner = tmp_path / "acme-runner" / ".treepos" / "runner.yaml"
    runner.parent.mkdir(parents=True)
    runner.write_text(INLINE % credential, encoding="utf-8")
    return runner


@pytest.mark.parametrize(
    ("live", "credential", "says"),
    [
        (LiveGitHub("env:KEY"), PAT, "never a token"),
        (LiveGitHub("runner"), "", "credential, which it doesn't declare"),
    ],
    ids=["a raw token", "no credential"],
)
def test_applying_to_github_is_refused_before_signing_in_without_what_it_needs(
    tmp_path: Path, live: LiveGitHub, credential: str, says: str
) -> None:
    with pytest.raises(BootstrapError, match=says):
        run_apply(tmp_path / "plan.json", runner=inline(tmp_path, credential), live=live)


BOT = Account(99, "treepos-bot")


def github_with_bot() -> MemoryGitHub:
    github = settled_github("acme")
    github.seed_members("acme", [OrgMember(1, "owner"), OrgMember(BOT.id, "member")])
    return github


def planned_against(runner: Path, services: Services, out: Path) -> list[str]:
    result = plan_result(run_plan(runner, live=LiveGitHub("runner"), services=services))
    out.write_text(json.dumps(result), encoding="utf-8")
    return [op["op"] for op in result["operations"]]  # type: ignore[index, union-attr]


def test_a_plan_made_against_github_is_applied_to_it_as_the_runners_account(
    tmp_path: Path,
) -> None:
    runner, out = inline(tmp_path, PAT), tmp_path / "plan.json"
    services = signed_in_as(github_with_bot(), BOT)
    assert planned_against(runner, services, out) != []
    run = run_apply(out, runner=runner, live=LiveGitHub("runner"), services=services)
    assert (run.findings, run.applied.complete, run.identity) == ((), True, BOT)
    assert planned_against(runner, services, out) == []


def test_a_plan_made_as_another_account_is_refused_before_anything_is_written(
    tmp_path: Path,
) -> None:
    runner, out = inline(tmp_path, PAT), tmp_path / "plan.json"
    github = github_with_bot()
    planned_against(runner, signed_in_as(github, BOT), out)
    other = signed_in_as(github, Account(98, "someone-else"))
    with pytest.raises(BootstrapError, match="planned as account 99"):
        run_apply(out, runner=runner, live=LiveGitHub("runner"), services=other)
    assert not github.properties("acme")


def test_an_orgs_settings_planned_against_github_are_applied_as_the_runners_account(
    tmp_path: Path,
) -> None:
    runner, out = inline(tmp_path, PAT), tmp_path / "plan.json"
    github = MemoryGitHub(orgs=["acme"])  # as GitHub makes an org, unsettled
    github.seed_members("acme", [OrgMember(1, "owner"), OrgMember(BOT.id, "member")])
    services = signed_in_as(github, BOT)
    planned_against(runner, services, out)
    assert ("update", "organization") in planned(json.loads(out.read_text(encoding="utf-8")))
    run = run_apply(out, runner=runner, live=LiveGitHub("runner"), services=services)
    assert (run.findings, run.applied.complete) == ((), True)
    assert github.settings("acme")["default_repository_permission"] == "none"
