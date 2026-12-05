"""Running `plan`: the runner repo read from its folder, live GitHub from a live-state file."""

import json
from pathlib import Path

import pytest
from tests.support.github_state import OWNER, live_state, settled_github
from tests.support.memory_live import signed_in_as
from tests.support.plans import operation
from tests.support.runner import pat, runner
from tests.support.runner_repo import ORG_REF, acme, runner_repo
from tests.support.walk import written

from treepos.adapters.github_api.api import Account
from treepos.adapters.memory_source import MemorySource
from treepos.catalogue import OBJECT_TYPES
from treepos.core.codes import Code
from treepos.core.files import Branch
from treepos.core.paths import NodePath
from treepos.github.org_member.model import OrgMember
from treepos.github.team.operations import CreateTeam
from treepos.pipeline.errors import BootstrapError
from treepos.pipeline.live import LiveGitHub, LiveStateFile
from treepos.pipeline.plan.result import plan_result
from treepos.pipeline.plan.run import run_plan

ACME = NodePath(("acme",))

DEVS = written("team", "devs", github={"name": "devs", "parent": "Engineering"})
ENG = written("team", "eng", github={"name": "Engineering"})
TEAMS = [DEVS, ENG]
LIVE = live_state(
    acme={
        "members": [OWNER],
        "teams": [
            {"name": "Engineering", "privacy": "closed"},
            {"name": "old", "privacy": "secret"},
        ],
    }
)


def test_the_tree_is_planned_against_the_live_state_and_its_refs_beside_the_runner_make_no_preview(
    tmp_path: Path,
) -> None:
    repo = runner_repo(tmp_path, org=acme(teams=TEAMS), live=LIVE)
    run = run_plan(repo.runner, live=LiveStateFile(repo.live))
    assert run.findings == ()
    assert run.preview == ()
    assert run.plan is not None
    assert run.plan.org == "acme"
    result = plan_result(run)
    assert operation(result, "create", "team", "devs")["changes"]["parent"] == "engineering"
    # Removing old expects it as read, which another change to it since makes apply skip.
    assert operation(result, "delete", "team", "old")["preconditions"]["privacy"] == "secret"


def test_a_broken_org_file_holds_the_org_so_nothing_is_planned(tmp_path: Path) -> None:
    repo = runner_repo(tmp_path, org="kind: organization\nspec: [")
    run = run_plan(repo.runner, live=LiveStateFile(repo.live))
    assert [(f.code, f.node) for f in run.findings] == [(Code.RENDER_ERROR, ACME)]
    assert run.plan is None


def test_a_runner_file_holding_another_kind_is_an_invalid_runner_object(tmp_path: Path) -> None:
    repo = runner_repo(tmp_path, runner=acme())
    run = run_plan(repo.runner, live=LiveStateFile(repo.live))
    assert [f.code for f in run.findings] == [Code.RUNNER_OBJECT_INVALID]
    assert run.plan is None


def test_an_org_held_plans_nothing_for_it_and_removes_nothing(tmp_path: Path) -> None:
    broken = written("team", "devs", github={"name": "devs", "colour": "red"})
    repo = runner_repo(tmp_path, org=acme(teams=[broken]), live=LIVE)
    run = run_plan(repo.runner, live=LiveStateFile(repo.live))
    assert run.plan is not None
    assert run.plan.operations == ()
    assert run.plan.held == {ACME: (Code.UNKNOWN_FIELD,)}


def test_an_org_the_live_state_lacks_is_unreadable_so_holds_the_org(tmp_path: Path) -> None:
    repo = runner_repo(tmp_path, live="orgs: {other: {}}\n")
    run = run_plan(repo.runner, live=LiveStateFile(repo.live))
    *unreadable, held = run.findings
    assert {(f.code, f.node) for f in unreadable} == {(Code.LIVE_UNREADABLE, ACME)}
    assert {f.params["type"] for f in unreadable} == set(OBJECT_TYPES)
    assert (held.code, held.node) == (Code.NODE_HELD, ACME)
    assert run.plan is not None
    assert run.plan.operations == ()


def test_the_whole_result_is_json(tmp_path: Path) -> None:
    repo = runner_repo(tmp_path, org=acme(teams=TEAMS), live=LIVE)
    run = run_plan(repo.runner, live=LiveStateFile(repo.live))
    result = json.loads(json.dumps(plan_result(run)))
    assert result == plan_result(run)
    assert (result["sources"], result["applicable"]) == ([], True)


def test_a_run_that_cant_start_is_a_bootstrap_error_before_anything_is_read(
    tmp_path: Path,
) -> None:
    repo = runner_repo(tmp_path, live="orgs: [")
    with pytest.raises(BootstrapError, match=r"github.yaml"):
        run_plan(repo.runner, live=LiveStateFile(repo.live))


def test_a_runner_whose_credential_couldnt_be_built_has_its_findings_never_a_sign_in(
    tmp_path: Path,
) -> None:
    broken = runner(ORG_REF, credential=written("credential/fine_grained_pat"))
    run = run_plan(runner_repo(tmp_path, runner=broken).runner, live=LiveGitHub("runner"))
    assert run.plan is None
    assert any(f.code is Code.SCHEMA_INVALID for f in run.findings)
    assert run.preview == ()


def test_a_runner_that_declares_no_credential_cant_sign_in_and_says_what_to_do(
    tmp_path: Path,
) -> None:
    with pytest.raises(BootstrapError, match="declares no credential that could be read"):
        run_plan(runner_repo(tmp_path).runner, live=LiveGitHub("runner"))


def test_a_runner_file_holding_a_policy_around_the_runner_is_refused(tmp_path: Path) -> None:
    wrapped = written("policy", "around", child=runner(ORG_REF))
    repo = runner_repo(tmp_path, runner=wrapped)
    run = run_plan(repo.runner, live=LiveStateFile(repo.live))
    assert run.plan is None
    *denied, refused = (f.code for f in run.findings)  # a policy with no rules denies everything
    assert (set(denied), refused) == ({Code.POLICY_VIOLATION}, Code.RUNNER_OBJECT_INVALID)


def test_a_team_planned_against_github_is_left_by_the_account_it_signs_in_as(
    tmp_path: Path,
) -> None:
    github = settled_github("acme")
    github.seed_members("acme", [OrgMember(1, "owner"), OrgMember(99, "member")])
    services = signed_in_as(github, Account(99, "treepos-bot"))
    repo = runner_repo(tmp_path, org=acme(teams=TEAMS))
    run = run_plan(repo.runner, live=LiveGitHub("runner"), services=services)
    assert run.plan is not None
    left = [p.operation for p in run.plan.operations if p.type == "team_member"]
    assert {(op.team, op.account) for op in left} == {("devs", 99), ("engineering", 99)}
    assert run.identity == Account(99, "treepos-bot")


def test_a_ref_into_another_repo_is_read_once_the_run_has_signed_in(tmp_path: Path) -> None:
    ops = written(
        "ref/repo",
        "ops",
        repo="platform-config",
        path="teams/ops.yaml",
        at=written("revision/branch", name="main"),
    )
    shared = "kind: team\nhandle: ops\nspec: {github: {name: ops}}\n"
    elsewhere = MemorySource({"platform-config": {Branch("main"): {"teams/ops.yaml": shared}}})
    github = settled_github("acme")
    github.seed_members("acme", [OrgMember(1, "owner")])
    services = signed_in_as(github, Account(1, "will"), elsewhere=elsewhere)
    repo = runner_repo(
        tmp_path,
        org=acme(teams=[*TEAMS, ops]),
        runner=runner(ORG_REF, credential=pat("will", "KEY")),
    )
    run = run_plan(repo.runner, live=LiveGitHub("runner"), services=services)
    assert run.findings == ()
    assert run.plan is not None
    made = {
        p.operation.team.name for p in run.plan.operations if isinstance(p.operation, CreateTeam)
    }
    assert made == {"devs", "Engineering", "ops"}
