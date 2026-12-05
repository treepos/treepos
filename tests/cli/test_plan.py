"""`treepos plan`: the result to `--out`, the log to stderr, and the exit code the run earned."""

import base64
import json
from pathlib import Path
from typing import Any

import httpx
import pytest
import respx
from tests.support.github_answers import API, user
from tests.support.github_state import settled
from tests.support.plans import planned
from tests.support.repo import TREE_ID
from tests.support.runner_repo import RunnerRepo, acme, runner_repo
from tests.support.walk import written

from treepos.catalogue import OBJECT_TYPES
from treepos.cli.main import main
from treepos.cli.plan import changes

DEVS = written("team", "devs", github={"name": "devs"})
BROKEN = written("team", "devs", github={"name": "devs"}, colour="red")  # a field no team has
OPS = written(
    "ref/repo",
    "ops",
    repo="platform-config",
    path="teams/ops.yaml",
    at=written("revision/branch", name="main"),
)
TOKEN = ["--credential", "env:TREEPOS_TEST_TOKEN"]


def plan_of(repo: RunnerRepo) -> Any:
    return json.loads(repo.plan.read_text(encoding="utf-8"))


def plan_with_token(repo: RunnerRepo, *options: str) -> list[str]:
    """`plan`, reading GitHub with a raw token rather than a live-state file."""
    return ["plan", *repo.runner_option, *TOKEN, *repo.plan_out_option, *options]


def test_a_clean_plan_is_written_to_out_and_exits_0(tmp_path: Path) -> None:
    repo = runner_repo(tmp_path, org=acme(teams=[DEVS]))
    assert main(repo.plan_arguments) == 0
    made = plan_of(repo)
    assert (made["command"], made["ok"]) == ("plan", True)
    assert ("create", "team") in planned(made)


def test_a_runner_file_of_any_name_reads_its_refs_from_its_own_folder(tmp_path: Path) -> None:
    repo = runner_repo(tmp_path, org=acme(teams=[DEVS]))
    work = tmp_path / "work"
    work.mkdir()
    repo.runner.replace(work / "acme.yaml")
    (repo.folder / "org.yaml").replace(work / "org.yaml")
    arguments = ["plan", "--runner", str(work / "acme.yaml"), *repo.live_option]
    assert main([*arguments, *repo.plan_out_option]) == 0
    made = plan_of(repo)
    assert made["tree_id"] == TREE_ID
    assert ("create", "team") in planned(made)  # the team org.yaml, beside it, declares


def test_the_runner_file_must_be_named(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    repo = runner_repo(tmp_path)
    assert main(["plan", *repo.live_option, *repo.plan_out_option]) == 2
    assert "--runner" in capsys.readouterr().err


def test_out_dash_writes_the_result_to_stdout(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    repo = runner_repo(tmp_path)
    assert main(["plan", *repo.runner_option, *repo.live_option, "--out", "-"]) == 0
    assert json.loads(capsys.readouterr().out)["command"] == "plan"


def test_error_findings_are_logged_written_and_exit_1(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    repo = runner_repo(tmp_path, org=acme(teams=[BROKEN]))
    assert main(repo.plan_arguments) == 1
    assert "unknown_field" in capsys.readouterr().err
    made = plan_of(repo)
    assert made["ok"] is False
    assert "unknown_field" in [f["code"] for f in made["findings"]]


def test_an_error_that_stops_the_run_exits_2_and_is_still_written(tmp_path: Path) -> None:
    repo = runner_repo(tmp_path, runner=acme())  # a runner file holding another kind
    assert main(repo.plan_arguments) == 2
    assert plan_of(repo)["applicable"] is False


def test_a_run_that_cant_start_exits_2_saying_why_and_writes_nothing(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    repo = runner_repo(tmp_path, live="orgs: [")
    assert main(repo.plan_arguments) == 2
    assert "github.yaml" in capsys.readouterr().err
    assert not repo.plan.exists()


def test_without_a_live_state_file_the_runners_credential_isnt_read_yet_so_plan_exits_2(
    tmp_path: Path,
) -> None:
    repo = runner_repo(tmp_path)
    assert main(["plan", *repo.runner_option, *repo.plan_out_option]) == 2
    assert not repo.plan.exists()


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
    org: Any = {"login": "acme", "plan": {"name": "free"}} | settled()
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
    repo = runner_repo(tmp_path, org=acme(teams=[DEVS]))
    assert main(plan_with_token(repo, "--runner-repo-id", "812044")) == 0
    assert listed.calls.last.request.headers["Authorization"].endswith("t0k-secret")
    made = plan_of(repo)
    assert (made["preview"], made["applicable"]) == (["raw_token"], False)
    # The token's account, which GitHub makes the team's maintainer, is taken out of it, and it
    # stays in the org.
    assert ("remove", "team_member") in planned(made)
    assert ("remove", "org_member") not in planned(made)
    assert "t0k-secret" not in repo.plan.read_text(encoding="utf-8")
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
    repo = runner_repo(tmp_path, org=acme(teams=[DEVS]))
    assert main(plan_with_token(repo, "--runner-repo-id", "812044")) == 1
    made = plan_of(repo)
    *unreadable, held = made["findings"]
    assert {f["code"] for f in unreadable} == {"live_unreadable"}
    # Every type but the org's members, which GitHub answered above.
    assert {f["params"]["type"] for f in unreadable} == set(OBJECT_TYPES) - {"org_member"}
    assert held["code"] == "node_held"
    assert made["operations"] == []
    assert "t0k" not in repo.plan.read_text(encoding="utf-8")


@respx.mock
def test_a_token_whose_account_cant_be_read_exits_2_never_naming_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("TREEPOS_TEST_TOKEN", "t0k-secret")
    respx.get("https://api.github.com/user").mock(
        return_value=httpx.Response(401, json={"message": "Bad credentials"})
    )
    assert main(plan_with_token(runner_repo(tmp_path))) == 2
    log = capsys.readouterr().err
    assert "the token's account can't be read: GitHub answered 401: Bad credentials" in log
    assert "t0k-secret" not in log


def test_a_result_that_cant_be_written_exits_2_after_logging_the_findings(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    repo = runner_repo(tmp_path, org=acme(teams=[BROKEN]))
    out = ["--out", str(tmp_path / "missing" / "plan.json")]
    assert main(["plan", *repo.runner_option, *repo.live_option, *out]) == 2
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
    repo = runner_repo(tmp_path, org=acme(teams=[DEVS, OPS]))
    assert main(plan_with_token(repo)) == 0
    assert shared.calls.last.request.url.params["ref"] == "refs/heads/main"
    created = [op["target"]["name"] for op in plan_of(repo)["operations"] if op["op"] == "create"]
    assert created == ["devs", "ops"]


def test_a_ref_into_another_repo_is_unresolved_against_a_live_state_file(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    repo = runner_repo(tmp_path, org=acme(teams=[DEVS, OPS]))
    assert main(repo.plan_arguments) == 1
    assert "live-state file doesn't sign in" in capsys.readouterr().err


def test_the_workflow_is_told_whether_theres_a_change_to_apply(tmp_path: Path) -> None:
    repo = runner_repo(tmp_path, org=acme(teams=[DEVS]))
    outputs = tmp_path / "github-output"
    outputs.write_text("earlier=kept\n", encoding="utf-8")
    assert main([*repo.plan_arguments, "--github-output", str(outputs)]) == 0
    assert outputs.read_text(encoding="utf-8") == "earlier=kept\nchanges=true\n"


def test_a_plan_that_cant_be_applied_has_no_change_to_apply_whatever_it_plans() -> None:
    assert changes({"applicable": False, "operations": [{"op": "create"}]}) is False
    assert changes({"applicable": True, "operations": []}) is False


def test_the_workflow_run_planning_is_recorded_in_the_plan(tmp_path: Path) -> None:
    repo = runner_repo(tmp_path)
    assert main([*repo.plan_arguments, "--run-id", "11872345678"]) == 0
    assert plan_of(repo)["run_id"] == "11872345678"
