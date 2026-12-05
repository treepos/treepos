"""`treepos plan`: the result to `--out`, the log to stderr, and the exit code the run earned."""

import base64
import json
from pathlib import Path
from typing import Any

import httpx
import pytest
import respx
from tests.support.github_answers import API, user

from treepos.cli.main import main
from treepos.cli.plan import changes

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
    - {kind: team, handle: devs, spec: {github: {name: devs}}}
"""


def repo(tmp_path: Path, *, runner: str = RUNNER, org: str = ORG) -> list[str]:
    """The runner repo and a live state written under `tmp_path`, as the arguments to plan them."""
    treepos = tmp_path / "acme-runner" / ".treepos"
    treepos.mkdir(parents=True)
    (treepos / "runner.yaml").write_text(runner, encoding="utf-8")
    (treepos / "org.yaml").write_text(org, encoding="utf-8")
    settings = ", ".join(f"{k}: {str(v).lower()}" for k, v in TREEPOS_DEFAULTS.items())
    live = f"orgs: {{acme: {{members: [{{id: 1, role: owner}}], {settings}}}}}\n"
    (tmp_path / "github.yaml").write_text(live, encoding="utf-8")
    return [
        "plan",
        "--runner",
        str(treepos / "runner.yaml"),
        "--live-state",
        str(tmp_path / "github.yaml"),
        "--out",
        str(tmp_path / "plan.json"),
    ]


def written(tmp_path: Path) -> Any:
    return json.loads((tmp_path / "plan.json").read_text(encoding="utf-8"))


def test_a_clean_plan_is_written_to_out_and_exits_0(tmp_path: Path) -> None:
    assert main(repo(tmp_path)) == 0
    result = written(tmp_path)
    assert (result["command"], result["ok"]) == ("plan", True)
    assert [op["op"] for op in result["operations"]] == ["define", "create"]


def test_a_runner_file_of_any_name_reads_its_refs_from_its_own_folder(tmp_path: Path) -> None:
    arguments = repo(tmp_path)
    runner = Path(arguments[2])
    work = tmp_path / "work"
    work.mkdir()
    runner.replace(work / "acme.yaml")
    (runner.parent / "org.yaml").replace(work / "org.yaml")
    arguments[2] = str(work / "acme.yaml")
    assert main(arguments) == 0
    result = written(tmp_path)
    assert result["tree_id"] == "812044"
    assert [op["op"] for op in result["operations"]] == ["define", "create"]


def test_the_runner_file_must_be_named(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    arguments = repo(tmp_path)
    del arguments[1:3]
    assert main(arguments) == 2
    assert "--runner" in capsys.readouterr().err


def test_out_dash_writes_the_result_to_stdout(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    arguments = repo(tmp_path)
    arguments[-1] = "-"
    assert main(arguments) == 0
    assert json.loads(capsys.readouterr().out)["command"] == "plan"


def test_error_findings_are_logged_written_and_exit_1(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    broken = ORG.replace("{github: {name: devs}}", "{github: {name: devs}, colour: red}")
    assert main(repo(tmp_path, org=broken)) == 1
    log = capsys.readouterr().err
    assert "error unknown_field acme: isn't a field of team" in log
    assert ".treepos@local:org.yaml:" in log
    assert written(tmp_path)["ok"] is False


def test_an_error_that_stops_the_run_exits_2_and_is_still_written(tmp_path: Path) -> None:
    assert main(repo(tmp_path, runner=ORG)) == 2
    assert written(tmp_path)["applicable"] is False


def test_a_run_that_cant_start_exits_2_saying_why_and_writes_nothing(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    arguments = repo(tmp_path)
    (tmp_path / "github.yaml").write_text("orgs: [", encoding="utf-8")
    assert main(arguments) == 2
    assert "github.yaml" in capsys.readouterr().err
    assert not (tmp_path / "plan.json").exists()


def test_without_a_live_state_file_plan_reads_github_with_the_runners_credential_not_read_yet(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    arguments = repo(tmp_path)
    del arguments[3:5]
    assert main(arguments) == 2
    assert "env:<VAR>, file:<path>, stdin or gh" in capsys.readouterr().err


TREEPOS_DEFAULTS = {
    "default_repository_permission": "none",
    "members_can_create_repositories": False,
    "members_can_create_public_repositories": False,
    "members_can_create_private_repositories": False,
}  # an org's settings as treepos sets them unless written, so nothing plans them


def members(*, admin: list[dict[str, Any]], member: list[dict[str, Any]] | None = None) -> None:
    """Answer the org's members, owners and plain, and its invitations, of which it has none."""
    for role, users in (("admin", admin), ("member", member or [])):
        respx.get(f"{API}/orgs/acme/members", params={"role": role}).mock(
            return_value=httpx.Response(200, json=users)
        )
    respx.get(f"{API}/orgs/acme/invitations").mock(return_value=httpx.Response(200, json=[]))


def repos(*, status: int = 200) -> None:
    """The org itself, on GitHub Free, and its repos, their custom property values and
    definitions: none, or each answering `status`."""
    answer: Any = [] if status == 200 else {"message": "Bad credentials"}
    for path in ("repos", "properties/values", "properties/schema"):
        respx.get(f"{API}/orgs/acme/{path}").mock(return_value=httpx.Response(status, json=answer))
    org: Any = {"login": "acme", "plan": {"name": "free"}} | TREEPOS_DEFAULTS
    org = org if status == 200 else answer
    respx.get(f"{API}/orgs/acme").mock(return_value=httpx.Response(status, json=org))


@respx.mock
def test_a_raw_token_plans_against_github_as_a_preview_never_naming_the_token(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("TREEPOS_TEST_TOKEN", "t0k-secret")
    bot = 99  # the token's own account, a member nobody declares
    respx.get(f"{API}/user").mock(return_value=httpx.Response(200, json=user(bot, "treepos-bot")))
    listed = respx.get(f"{API}/orgs/acme/teams").mock(return_value=httpx.Response(200, json=[]))
    members(admin=[user(1, "will")], member=[user(bot, "treepos-bot")])
    repos()
    arguments = repo(tmp_path)
    arguments[3:5] = ["--credential", "env:TREEPOS_TEST_TOKEN"]
    arguments += ["--runner-repo-id", "812044"]
    assert main(arguments) == 0
    assert listed.calls.last.request.headers["Authorization"].endswith("t0k-secret")
    result = written(tmp_path)
    assert (result["preview"], result["applicable"]) == (["raw_token"], False)
    # The mark properties defined, the team made, and the token's account, which GitHub makes the
    # team's maintainer, taken out of it; it stays in the org.
    assert [op["op"] for op in result["operations"]] == ["define", "create", "remove"]
    assert result["operations"][2]["target"]["kind"] == "team_member"
    assert "t0k-secret" not in (tmp_path / "plan.json").read_text(encoding="utf-8")
    assert "t0k-secret" not in capsys.readouterr().err


@respx.mock
def test_github_that_cant_be_read_holds_the_org_and_plans_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("TREEPOS_TEST_TOKEN", "t0k")
    respx.get(f"{API}/user").mock(return_value=httpx.Response(200, json=user(1, "will")))
    respx.get(f"{API}/orgs/acme/teams").mock(
        return_value=httpx.Response(401, json={"message": "Bad credentials"})
    )
    members(admin=[user(1, "will")])
    repos(status=401)
    arguments = repo(tmp_path)
    arguments[3:5] = ["--credential", "env:TREEPOS_TEST_TOKEN"]
    arguments += ["--runner-repo-id", "812044"]
    assert main(arguments) == 1
    result = written(tmp_path)
    unreadable = [(f["code"], f["params"]["type"]) for f in result["findings"][:-1]]
    assert unreadable == [
        ("live_unreadable", "mark_properties"),
        ("live_unreadable", "organization"),
        ("live_unreadable", "repository"),
        ("live_unreadable", "team"),
        ("live_unreadable", "team_member"),
    ]
    assert result["findings"][-1]["code"] == "node_held"
    assert result["operations"] == []
    assert "t0k" not in (tmp_path / "plan.json").read_text(encoding="utf-8")


@respx.mock
def test_a_token_whose_account_cant_be_read_exits_2_never_naming_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("TREEPOS_TEST_TOKEN", "t0k-secret")
    respx.get("https://api.github.com/user").mock(
        return_value=httpx.Response(401, json={"message": "Bad credentials"})
    )
    arguments = repo(tmp_path)
    arguments[3:5] = ["--credential", "env:TREEPOS_TEST_TOKEN"]
    assert main(arguments) == 2
    log = capsys.readouterr().err
    assert "the token's account can't be read: GitHub answered 401: Bad credentials" in log
    assert "t0k-secret" not in log


def test_a_result_that_cant_be_written_exits_2_after_logging_the_findings(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    arguments = repo(
        tmp_path, org=ORG.replace("{github: {name: devs}}", "{github: {name: devs}, colour: red}")
    )
    arguments[-1] = str(tmp_path / "missing" / "plan.json")
    assert main(arguments) == 2
    log = capsys.readouterr().err
    assert "unknown_field" in log
    assert "can't be written" in log


SHARED = "kind: team\nhandle: ops\nspec: {github: {name: ops}}\n"


@respx.mock
def test_a_ref_into_another_repo_is_read_from_github_once_signed_in(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("TREEPOS_TEST_TOKEN", "t0k")
    respx.get(f"{API}/user").mock(return_value=httpx.Response(200, json=user(1, "will")))
    respx.get(f"{API}/orgs/acme/teams").mock(return_value=httpx.Response(200, json=[]))
    members(admin=[user(1, "will")])
    repos()
    shared = respx.get(f"{API}/repos/acme/platform-config/contents/teams/ops.yaml").mock(
        return_value=httpx.Response(
            200,
            json={
                "type": "file",
                "encoding": "base64",
                "content": base64.b64encode(SHARED.encode()).decode(),
            },
        )
    )
    ref = (
        "{kind: ref/repo, handle: ops, spec: {repo: platform-config,"
        " path: teams/ops.yaml, at: {kind: revision/branch, spec: {name: main}}}}"
    )
    org = ORG.replace("{github: {name: devs}}}", "{github: {name: devs}}}\n    - " + ref)
    arguments = repo(tmp_path, org=org)
    arguments[3:5] = ["--credential", "env:TREEPOS_TEST_TOKEN"]
    assert main(arguments) == 0
    assert shared.calls.last.request.url.params["ref"] == "refs/heads/main"
    created = [
        op["target"]["name"] for op in written(tmp_path)["operations"] if op["op"] == "create"
    ]
    assert created == ["devs", "ops"]


def test_a_ref_into_another_repo_is_unresolved_against_a_live_state_file(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    ref = (
        "{kind: ref/repo, handle: ops, spec: {repo: platform-config,"
        " path: teams/ops.yaml, at: {kind: revision/branch, spec: {name: main}}}}"
    )
    org = ORG.replace("{github: {name: devs}}}", "{github: {name: devs}}}\n    - " + ref)
    assert main(repo(tmp_path, org=org)) == 1
    assert "live-state file doesn't sign in" in capsys.readouterr().err


def test_the_workflow_is_told_whether_theres_a_change_to_apply(tmp_path: Path) -> None:
    arguments = repo(tmp_path)
    outputs = tmp_path / "github-output"
    outputs.write_text("earlier=kept\n", encoding="utf-8")
    assert main([*arguments, "--github-output", str(outputs)]) == 0
    assert outputs.read_text(encoding="utf-8") == "earlier=kept\nchanges=true\n"


def test_a_plan_that_cant_be_applied_has_no_change_to_apply_whatever_it_plans() -> None:
    result = {"applicable": False, "operations": [{"op": "create"}]}
    assert changes(result) is False
    assert changes({"applicable": True, "operations": []}) is False


def test_the_workflow_run_planning_is_recorded_in_the_plan(tmp_path: Path) -> None:
    assert main([*repo(tmp_path), "--run-id", "11872345678"]) == 0
    assert written(tmp_path)["run_id"] == "11872345678"
