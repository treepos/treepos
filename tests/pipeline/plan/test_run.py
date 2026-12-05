"""Running `plan`: the runner repo read from its folder, live GitHub from a live-state file."""

import json
from pathlib import Path

import pytest
from tests.support.memory_live import signed_in_as

from treepos.adapters.github_api.api import Account
from treepos.adapters.memory_github.store import MemoryGitHub
from treepos.adapters.memory_source import MemorySource
from treepos.core.codes import Code
from treepos.core.files import Branch
from treepos.core.paths import NodePath
from treepos.github.mark_properties.operations import DefineMarkProperties
from treepos.github.org_member.model import OrgMember
from treepos.github.team.operations import CreateTeam, DeleteTeam
from treepos.pipeline.errors import BootstrapError
from treepos.pipeline.live import LiveGitHub, LiveStateFile
from treepos.pipeline.plan.result import plan_result
from treepos.pipeline.plan.run import run_plan

ACME = NodePath(("acme",))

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
    - {kind: team, handle: devs, spec: {github: {name: devs, parent: Engineering}}}
    - {kind: team, handle: eng, spec: {github: {name: Engineering}}}
"""

LIVE = """orgs:
  acme:
    default_repository_permission: none
    members_can_create_repositories: false
    members_can_create_public_repositories: false
    members_can_create_private_repositories: false
    members:
      - {id: 1, role: owner}
    teams:
      - {name: Engineering, privacy: closed}
      - {name: old, privacy: secret}
"""


def repo(tmp_path: Path, *, runner: str = RUNNER, org: str = ORG, live: str = LIVE) -> Path:
    (tmp_path / "acme-runner" / ".treepos").mkdir(parents=True)
    (tmp_path / "acme-runner" / ".treepos" / "runner.yaml").write_text(runner, encoding="utf-8")
    (tmp_path / "acme-runner" / ".treepos" / "org.yaml").write_text(org, encoding="utf-8")
    (tmp_path / "github.yaml").write_text(live, encoding="utf-8")
    return tmp_path / "acme-runner" / ".treepos" / "runner.yaml"


def test_the_tree_is_planned_against_the_live_state_and_its_refs_beside_the_runner_make_no_preview(
    tmp_path: Path,
) -> None:
    run = run_plan(repo(tmp_path), live=LiveStateFile(tmp_path / "github.yaml"))
    assert run.findings == ()
    assert run.preview == ()
    assert run.plan is not None
    assert run.plan.org == "acme"
    [define, create, delete] = run.plan.operations
    assert define.operation == DefineMarkProperties()
    assert isinstance(create.operation, CreateTeam)
    assert (create.operation.team.name, create.operation.team.parent) == ("devs", "engineering")
    assert delete.operation == DeleteTeam(
        "old",
        expect={
            "id": 2,
            "name": "old",
            "privacy": "secret",
            "parent": None,
            "description": "",
            "notification_setting": "notifications_enabled",
        },
    )


def test_a_broken_org_file_holds_the_org_so_nothing_is_planned(tmp_path: Path) -> None:
    run = run_plan(
        repo(tmp_path, org="kind: organization\nspec: ["),
        live=LiveStateFile(tmp_path / "github.yaml"),
    )
    assert [(f.code, f.node) for f in run.findings] == [(Code.RENDER_ERROR, ACME)]
    assert run.plan is None


def test_a_runner_file_holding_another_kind_is_an_invalid_runner_object(tmp_path: Path) -> None:
    run = run_plan(repo(tmp_path, runner=ORG), live=LiveStateFile(tmp_path / "github.yaml"))
    assert [f.code for f in run.findings] == [Code.RUNNER_OBJECT_INVALID]
    assert run.plan is None


def test_an_org_held_plans_nothing_for_it_and_removes_nothing(tmp_path: Path) -> None:
    broken = ORG.replace("{name: devs, parent: Engineering}", "{name: devs, colour: red}")
    run = run_plan(repo(tmp_path, org=broken), live=LiveStateFile(tmp_path / "github.yaml"))
    assert run.plan is not None
    assert run.plan.operations == ()
    assert run.plan.held == {ACME: (Code.UNKNOWN_FIELD,)}


def test_an_org_the_live_state_lacks_is_unreadable_so_holds_the_org(tmp_path: Path) -> None:
    run = run_plan(
        repo(tmp_path, live="orgs: {other: {}}\n"), live=LiveStateFile(tmp_path / "github.yaml")
    )
    assert [(f.code, f.node, f.params.get("type")) for f in run.findings] == [
        (Code.LIVE_UNREADABLE, ACME, "mark_properties"),
        (Code.LIVE_UNREADABLE, ACME, "organization"),
        (Code.LIVE_UNREADABLE, ACME, "repository"),
        (Code.LIVE_UNREADABLE, ACME, "team"),
        (Code.LIVE_UNREADABLE, ACME, "org_member"),
        (Code.LIVE_UNREADABLE, ACME, "team_member"),
        (Code.NODE_HELD, ACME, None),
    ]
    assert run.plan is not None
    assert run.plan.operations == ()


def test_the_whole_result_is_json(tmp_path: Path) -> None:
    run = run_plan(repo(tmp_path), live=LiveStateFile(tmp_path / "github.yaml"))
    result = json.loads(json.dumps(plan_result(run)))
    assert [op["op"] for op in result["operations"]] == ["define", "create", "delete"]
    assert (result["sources"], result["applicable"]) == ([], True)


def test_a_run_that_cant_start_is_a_bootstrap_error_before_anything_is_read(
    tmp_path: Path,
) -> None:
    runner = repo(tmp_path)
    (tmp_path / "github.yaml").write_text("orgs: [", encoding="utf-8")
    with pytest.raises(BootstrapError, match=r"github.yaml"):
        run_plan(runner, live=LiveStateFile(tmp_path / "github.yaml"))


def test_a_runner_whose_credential_couldnt_be_built_has_its_findings_never_a_sign_in(
    tmp_path: Path,
) -> None:
    pat = "{kind: credential/fine_grained_pat, spec: {}}"
    broken = f"{RUNNER}  credential: {pat}\n"
    run = run_plan(repo(tmp_path, runner=broken), live=LiveGitHub("runner"))
    assert run.plan is None
    assert any(f.code is Code.SCHEMA_INVALID for f in run.findings)
    assert run.preview == ()


def test_a_runner_that_declares_no_credential_cant_sign_in_and_says_what_to_do(
    tmp_path: Path,
) -> None:
    with pytest.raises(BootstrapError, match="declares no credential that could be read"):
        run_plan(repo(tmp_path), live=LiveGitHub("runner"))


def test_a_runner_file_holding_a_policy_around_the_runner_is_refused(tmp_path: Path) -> None:
    child = "".join(f"    {line}\n" for line in RUNNER.splitlines())
    wrapped = f"kind: policy\nhandle: around\nspec:\n  child:\n{child}"
    run = run_plan(repo(tmp_path, runner=wrapped), live=LiveStateFile(tmp_path / "github.yaml"))
    assert run.plan is None
    *denied, refused = (f.code for f in run.findings)  # a policy with no rules denies everything
    assert (set(denied), refused) == ({Code.POLICY_VIOLATION}, Code.RUNNER_OBJECT_INVALID)


def test_a_team_planned_against_github_is_left_by_the_account_it_signs_in_as(
    tmp_path: Path,
) -> None:
    github = MemoryGitHub(orgs=["acme"])
    github.seed_members("acme", [OrgMember(1, "owner"), OrgMember(99, "member")])
    services = signed_in_as(github, Account(99, "treepos-bot"))
    run = run_plan(repo(tmp_path), live=LiveGitHub("runner"), services=services)
    assert run.plan is not None
    left = [p.operation for p in run.plan.operations if p.type == "team_member"]
    assert {(op.team, op.account) for op in left} == {("devs", 99), ("engineering", 99)}
    assert run.identity == Account(99, "treepos-bot")


def test_a_ref_into_another_repo_is_read_once_the_run_has_signed_in(tmp_path: Path) -> None:
    ref = (
        "{kind: ref/repo, handle: ops, spec: {repo: platform-config,"
        " path: teams/ops.yaml, at: {kind: revision/branch, spec: {name: main}}}}"
    )
    org = ORG.replace(
        "handle: eng, spec: {github: {name: Engineering}}}",
        "handle: eng, spec: {github: {name: Engineering}}}\n    - " + ref,
    )
    shared = "kind: team\nhandle: ops\nspec: {github: {name: ops}}\n"
    elsewhere = MemorySource({"platform-config": {Branch("main"): {"teams/ops.yaml": shared}}})
    github = MemoryGitHub(orgs=["acme"])
    github.seed_members("acme", [OrgMember(1, "owner")])
    services = signed_in_as(github, Account(1, "will"), elsewhere=elsewhere)
    pat = (
        "  credential: {kind: credential/fine_grained_pat, spec: {account: will,"
        " keys: [{from: {kind: runner_secret/environment_secret,"
        " spec: {secret: KEY}}}]}}\n"
    )
    runner = repo(tmp_path, runner=RUNNER + pat, org=org)
    run = run_plan(runner, live=LiveGitHub("runner"), services=services)
    assert run.findings == ()
    assert run.plan is not None
    made = {
        p.operation.team.name for p in run.plan.operations if isinstance(p.operation, CreateTeam)
    }
    assert made == {"devs", "Engineering", "ops"}
