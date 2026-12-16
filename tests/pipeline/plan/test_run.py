"""Running `plan`: the tree read from the top file, live GitHub from a live-state file."""

import json
from pathlib import Path
from typing import Any

import pytest
from tests.support.github_state import OWNER, live_state, settled_github
from tests.support.memory_live import signed_in_as
from tests.support.plans import operation
from tests.support.runner_repo import RunnerRepo, acme, runner_repo
from tests.support.walk import written

from treepos.adapters.memory_source import MemorySource
from treepos.catalogue import OBJECT_TYPES
from treepos.core.codes import Code
from treepos.core.files import Branch
from treepos.core.findings import Finding
from treepos.core.paths import NodePath
from treepos.github.org_member.model import OrgMember
from treepos.github.team.operations import CreateTeam
from treepos.pipeline.errors import BootstrapError
from treepos.pipeline.plan.result import plan_result
from treepos.pipeline.plan.run import PlanRun, run_plan
from treepos.pipeline.sign_in.credential import fine_grained_pat
from treepos.pipeline.sign_in.live import LiveGitHub, LiveStateFile
from treepos.ports.sign_in import Account

ACME = NodePath(("acme",))
BROKEN = "kind: organization\nspec: ["  # a top file that can't be rendered
PAT = fine_grained_pat(["KEY"])  # the runner's credential

DEVS = written("team", "devs", github={"name": "devs", "parent": "Engineering"})
ENG = written("team", "eng", github={"name": "Engineering", "privacy": "closed"})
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


def planned_from_file(repo: RunnerRepo) -> PlanRun:
    """`repo`'s tree planned against its live-state file."""
    return run_plan(repo.top, live=LiveStateFile(repo.live))


def test_the_tree_is_planned_against_the_live_state_and_its_refs_beside_the_runner_make_no_preview(
    tmp_path: Path,
) -> None:
    repo = runner_repo(tmp_path, org=acme(teams=TEAMS), live=LIVE)
    run = planned_from_file(repo)
    assert run.preview == ()
    assert run.plan is not None
    assert run.plan.org == "acme"
    result: Any = plan_result(run)
    assert operation(result, "create", "team", "devs")["changes"]["parent"] == "engineering"
    # Removing old expects it as read, which another change to it since makes apply skip.
    assert operation(result, "delete", "team", "old")["preconditions"]["privacy"] == "secret"


def test_a_broken_top_file_plans_nothing_its_finding_the_roots(tmp_path: Path) -> None:
    run = planned_from_file(runner_repo(tmp_path, org=BROKEN))
    # Nothing it says can be read, so not which org it holds either.
    assert {(f.code, f.node) for f in run.findings} == {(Code.RENDER_ERROR, NodePath())}
    assert run.plan is None


def test_a_top_file_holding_no_org_plans_nothing(tmp_path: Path) -> None:
    team = written("team", "devs", github={"name": "devs"})
    run = planned_from_file(runner_repo(tmp_path, org=team))
    assert Code.SCHEMA_INVALID in {f.code for f in run.findings}
    assert run.plan is None
    assert run.snapshot is not None  # the live-state file was read


def test_an_org_held_plans_nothing_for_it_and_removes_nothing(tmp_path: Path) -> None:
    broken = written("team", "devs", github={"name": "devs", "colour": "red"})
    repo = runner_repo(tmp_path, org=acme(teams=[broken]), live=LIVE)
    run = planned_from_file(repo)
    assert run.plan is not None
    assert run.plan.operations == ()
    assert run.plan.held == {ACME: (Code.UNKNOWN_FIELD,)}


def test_an_org_the_live_state_lacks_is_unreadable_so_holds_the_org(tmp_path: Path) -> None:
    repo = runner_repo(tmp_path, live="orgs: {other: {}}\n")
    run = planned_from_file(repo)
    unreadable = [f for f in run.findings if f.code is Code.LIVE_UNREADABLE]
    assert {f.node for f in unreadable} == {ACME}
    assert {f.params["type"] for f in unreadable} == set(OBJECT_TYPES)
    assert [f.node for f in run.findings if f.code is Code.NODE_HELD] == [ACME]
    assert run.plan is not None
    assert run.plan.operations == ()


def test_a_repo_whose_marks_cant_be_read_holds_the_org_saying_why(tmp_path: Path) -> None:
    some_only = {"id": 5, "name": "api", "properties": {"treepos_owner": "org"}}
    live = live_state(acme={"members": [OWNER], "repos": [some_only]})
    run = planned_from_file(runner_repo(tmp_path, org=acme(teams=TEAMS), live=live))
    [unreadable] = [f for f in run.findings if f.code is Code.LIVE_UNREADABLE]
    assert unreadable.node == ACME
    assert unreadable.params == {
        "type": "repository",
        "reason": "acme's repo api's marks can't be read: the marks are in format None, which"
        " this engine doesn't read",
    }
    assert run.plan is not None
    assert run.plan.operations == ()


def test_the_whole_result_is_json(tmp_path: Path) -> None:
    repo = runner_repo(tmp_path, org=acme(teams=TEAMS), live=LIVE)
    run = planned_from_file(repo)
    result = json.loads(json.dumps(plan_result(run)))
    assert result == plan_result(run)
    assert (result["preview"], result["applicable"]) == ([], True)


def test_a_run_that_cant_start_is_a_bootstrap_error_before_anything_is_read(
    tmp_path: Path,
) -> None:
    repo = runner_repo(tmp_path, live="orgs: [")
    with pytest.raises(BootstrapError, match=r"github.yaml"):
        planned_from_file(repo)


def test_the_run_signs_in_before_it_reads_any_file(tmp_path: Path) -> None:
    repo = runner_repo(tmp_path, org=BROKEN)
    signed = signed_in_as(settled_github("acme"), Account(99, "treepos-bot"))
    run = run_plan(repo.top, live=LiveGitHub(PAT), services=signed)
    assert run.plan is None
    assert [f.code for f in run.findings] == [Code.RENDER_ERROR]
    assert run.identity == Account(99, "treepos-bot")


def test_a_team_planned_against_github_is_left_by_the_account_it_signs_in_as(
    tmp_path: Path,
) -> None:
    github = settled_github("acme")
    github.seed_members("acme", [OrgMember(1, "owner"), OrgMember(99, "member")])
    services = signed_in_as(github, Account(99, "treepos-bot"))
    repo = runner_repo(tmp_path, org=acme(teams=TEAMS))
    run = run_plan(repo.top, live=LiveGitHub(PAT), services=services)
    assert run.plan is not None
    left = [p.operation for p in run.plan.operations if p.type == "team_member"]
    assert {(op.team, op.account) for op in left} == {("devs", 99), ("engineering", 99)}
    assert run.identity == Account(99, "treepos-bot")


def test_a_ref_into_another_repo_is_read_once_the_run_has_signed_in(tmp_path: Path) -> None:
    ops = written(
        "ref/repo",
        "ops",
        repo="acme/platform-config",
        path="teams/ops.yaml",
        at=written("revision/branch", name="main"),
    )
    shared = "kind: team\nhandle: ops\nspec: {github: {name: ops}}\n"
    elsewhere = MemorySource({"acme/platform-config": {Branch("main"): {"teams/ops.yaml": shared}}})
    github = settled_github("acme")
    github.seed_members("acme", [OrgMember(1, "owner")])
    services = signed_in_as(github, Account(1, "will"), elsewhere=elsewhere)
    repo = runner_repo(tmp_path, org=acme(teams=[*TEAMS, ops]))
    run = run_plan(repo.top, live=LiveGitHub(PAT), services=services)
    assert run.plan is not None
    made = {
        p.operation.team.name for p in run.plan.operations if isinstance(p.operation, CreateTeam)
    }
    assert made == {"devs", "Engineering", "ops"}


def test_what_signing_in_found_starts_the_findings_even_where_no_plan_is_made(
    tmp_path: Path,
) -> None:
    signed = Finding(Code.CREDENTIAL_KEY_UNAUTHENTICATED, NodePath(), {"key": "key 2"})
    services = signed_in_as(settled_github("acme"), Account(99, "bot"), findings=(signed,))
    unplanned = run_plan(
        runner_repo(tmp_path, org=BROKEN).top, live=LiveGitHub(PAT), services=services
    )
    assert [f.code for f in unplanned.findings] == [
        Code.CREDENTIAL_KEY_UNAUTHENTICATED,
        Code.RENDER_ERROR,
    ]


def test_what_signing_in_found_is_in_a_plans_result(tmp_path: Path) -> None:
    signed = Finding(Code.CREDENTIAL_KEY_SIGNED_IN, NodePath(), {"key": "key 1"})
    github = settled_github("acme")
    github.seed_members("acme", [OrgMember(1, "owner")])
    services = signed_in_as(github, Account(1, "will"), findings=(signed,))
    run = run_plan(runner_repo(tmp_path, org=acme()).top, live=LiveGitHub(PAT), services=services)
    result: Any = plan_result(run)
    assert [(f["code"], f["level"]) for f in result["findings"]] == [
        ("credential_key_signed_in", "info")
    ]
