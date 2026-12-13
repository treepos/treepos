"""Someone the org suspends is removed by the next run whatever else is wrong, as docs/suspending.md
says, planned and applied for real."""

import json
from collections.abc import Mapping
from pathlib import Path
from typing import Any

import pytest
from tests.support.github_state import OWNER, live_state
from tests.support.org import organization
from tests.support.org_files import broken, team
from tests.support.people import account, people
from tests.support.repo import TREE_ID
from tests.support.runner_repo import RunnerRepo, runner_repo
from tests.support.walk import written

from treepos.adapters.memory_github.live_state import load
from treepos.adapters.renderer_none.parse import parse
from treepos.pipeline.apply.run import run_apply
from treepos.pipeline.live import LiveStateFile
from treepos.pipeline.plan.result import plan_result
from treepos.pipeline.plan.run import run_plan

ALICE, BOB = 2, 3


def org(*, members: tuple[str, ...] = ("will", "bob"), **spec: Any) -> dict[str, Any]:
    """`acme`, which lists bob and suspends that account, with its docs team's file beside it."""
    github = {"members": list(members)}
    given: dict[str, Any] = {"people": people(), "suspended": [BOB], "repositories": [team("docs")]}
    return organization(github=github, **(given | spec))


def removed(
    folder: Path, org: Mapping[str, Any] | str, *, docs: str | None = None, pending: bool = False
) -> set[int]:
    """Who a run of `org` removes from GitHub, where will, its owner, alice and bob are, bob
    only invited if `pending`."""
    live = live_state(acme={"members": [OWNER, {"id": ALICE}, {"id": BOB, "pending": pending}]})
    repo = runner_repo(folder, org=org, live=live)
    right = json.dumps(written("repository_config", "docs"))
    (repo.folder / "docs.yaml").write_text(docs or right, encoding="utf-8")
    before = members(repo)
    result = plan_result(run_plan(repo.top, tree_id=TREE_ID, live=LiveStateFile(repo.live)))
    repo.plan.write_text(json.dumps(result), encoding="utf-8")
    applied = run_apply(repo.plan, top=repo.top, tree_id=TREE_ID, live=LiveStateFile(repo.live))
    assert applied.applied.complete
    return before - members(repo)


def members(repo: RunnerRepo) -> set[int]:
    github = load(repo.live.read_text(encoding="utf-8"), file="github.yaml", parse=parse)
    return set(github.members("acme"))


def test_someone_suspended_is_removed_though_still_listed_as_is_anyone_not_listed(
    tmp_path: Path,
) -> None:
    assert removed(tmp_path, org()) == {ALICE, BOB}


def test_a_broken_teams_file_keeps_nobody_in_the_org(tmp_path: Path) -> None:
    assert removed(tmp_path, org(), docs=broken("docs")) == {ALICE, BOB}


@pytest.mark.parametrize(
    "mistake",
    [
        pytest.param({"members": ("will", "bob", "nobody")}, id="a member nobody knows"),
        pytest.param(
            {"people": people([account("will", 1), account("alice", 2, aliases=["Ally"])])},
            id="an account that's wrong, and the one suspended isn't in the registry",
        ),
        pytest.param({"repositories": [team("docs"), team("docs")]}, id="two repos with one name"),
    ],
)
def test_only_who_is_suspended_is_removed_while_the_orgs_own_file_has_a_mistake(
    tmp_path: Path, mistake: dict[str, Any]
) -> None:
    assert removed(tmp_path, org(**mistake)) == {BOB}


@pytest.mark.parametrize(
    "registry",
    [
        pytest.param(written("people", "acme-people", no_such_field=1), id="the registry's"),
        pytest.param(people([account("will", 1, no_such_field=1)]), id="an account's"),
    ],
)
def test_nobody_is_removed_while_the_people_file_cant_be_built(
    tmp_path: Path, registry: dict[str, Any]
) -> None:
    assert removed(tmp_path, org(people=registry)) == set()


def test_a_break_glass_owner_isnt_removed_though_suspended(tmp_path: Path) -> None:
    assert removed(tmp_path, org(suspended=[1, BOB])) == {BOB}


def test_an_invitation_they_havent_accepted_is_cancelled(tmp_path: Path) -> None:
    assert removed(tmp_path, org(), docs=broken("docs"), pending=True) == {ALICE, BOB}
