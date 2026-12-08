"""Repos declared in teams' files: what's planned as they're made, move between files, change
handles and are dropped, and while a file is broken.

A tree is written as its files, each by its name and the repos it declares, so a test shows the
change it's about: the trees before and after it, and every operation it plans. Each operation is
written as what it does to which repo, and for one that writes marks, the object they name, by its
node and its handle."""

import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest
from tests.support.github_state import OWNER, live_state
from tests.support.plans import edited_plan
from tests.support.runner_repo import RunnerRepo, acme, runner_repo
from tests.support.walk import ACME, written

from treepos.adapters.memory_github.live_state import load
from treepos.framework.identity import Identity
from treepos.pipeline.apply.run import run_apply
from treepos.pipeline.live import LiveStateFile
from treepos.pipeline.plan.result import plan_result
from treepos.pipeline.plan.run import run_plan

type Files = Mapping[str, Sequence[dict[str, Any]] | str]
"""Each file by its name: the repos it declares, or its text. `org` is the org's, and each other is
the config of the repo with its name as its handle."""

DATA, DOCS, INSIGHTS = (ACME.child(team) for team in ("data", "docs", "insights"))
ML = ACME.child("ml")
NODES = (ACME, DATA, DOCS, INSIGHTS, ML, DATA.child("ml"), INSIGHTS.child("ml"), ML.child("data"))
BROKEN = json.dumps(written("repository_config", "docs", no_such_field=1))


def repo(handle: str, name: str | None = None, *previously: str, **spec: Any) -> dict[str, Any]:
    """A repo's entry, named as its handle unless it's given a name, with the names it had."""
    github = {"name": name or handle}
    return written("repository", handle, github=github, previously=list(previously), **spec)


def team(handle: str, name: str | None = None, *previously: str) -> dict[str, Any]:
    """A repo's entry whose config is the file with its handle as its name: a team's file."""
    config = written("ref/file", handle, file=f"{handle}.yaml")
    return repo(handle, name, *previously, config=config)


@dataclass(frozen=True)
class Org:
    """`acme`, its files on disk and its live state, which each `run` changes."""

    on_disk: RunnerRepo

    def plan(self, files: Files) -> Any:
        """The plan for the tree in `files`, written where it's applied from."""
        for old in self.on_disk.folder.glob("*.yaml"):
            if old != self.on_disk.runner:
                old.unlink()
        for name, held in files.items():
            text = held if isinstance(held, str) else json.dumps(_document(name, held))
            (self.on_disk.folder / f"{name}.yaml").write_text(text, encoding="utf-8")
        result = plan_result(run_plan(self.on_disk.runner, live=LiveStateFile(self.on_disk.live)))
        self.on_disk.plan.write_text(json.dumps(result), encoding="utf-8")
        return result

    def apply(self) -> None:
        live = LiveStateFile(self.on_disk.live)
        applied = run_apply(self.on_disk.plan, runner=self.on_disk.runner, live=live)
        assert applied.applied.complete

    def run(self, files: Files) -> list[str]:
        """Plan the tree in `files` and apply it: the operations planned."""
        planned = operations(self.plan(files))
        self.apply()
        return planned

    @property
    def ids(self) -> dict[str, int | None]:
        """Each live repo's ID, by its name: which repo it is, whatever its marks say."""
        github = load(self.on_disk.live.read_text(encoding="utf-8"), file="github.yaml")
        return {each.name: each.id for each in github.repos("acme").values()}


def _document(name: str, repos: Sequence[dict[str, Any]]) -> dict[str, Any]:
    if name == "org":
        return acme(repositories=repos)
    return written("repository_config", name, repositories=repos)


def operations(result: Any) -> list[str]:
    """Each operation of the plan `result`, as the file's docstring says."""
    identity = Identity(result["tree_id"], ACME)
    nodes = {identity.node_id(node): str(node) for node in NODES}
    said: list[str] = []
    for each in result["operations"]:
        op, name, changes = each["op"], each["target"]["name"], each["changes"]
        match op:
            case "create" | "mark":
                marks = changes["marks"]
                node = nodes[marks["treepos_node"]]
                said.append(f"{op} {name} as {node} {marks['treepos_handle']}")
            case "update":
                said.append(f"update {name} {changes}")
            case _:
                said.append(f"{op} {name}")
    return said


def errors(result: Any) -> set[tuple[str, str]]:
    """Each error of the plan `result`, as its node and its code."""
    return {(f["node"], f["code"]) for f in result["findings"] if f["level"] == "error"}


@pytest.fixture
def org(tmp_path: Path) -> Org:
    return Org(runner_repo(tmp_path))


def test_repos_at_every_depth_are_made_in_one_run_each_marked_for_the_file_that_declares_it(
    org: Org,
) -> None:
    tree = {"org": [team("data")], "data": [team("ml"), repo("etl")], "ml": [repo("models")]}
    assert sorted(org.run(tree)) == [
        "create data as acme data",
        "create etl as acme/data etl",
        "create ml as acme/data ml",
        "create models as acme/data/ml models",
    ]
    assert org.run(tree) == []


TEAMS = [team("data"), team("docs")]
ETL_IN_DATA: Files = {"org": TEAMS, "data": [repo("etl")], "docs": []}
ML_IN_DATA: Files = {
    "org": [team("data")],
    "data": [team("ml"), repo("etl")],
    "ml": [repo("models")],
}


@pytest.mark.parametrize(
    ("before", "after", "planned"),
    [
        pytest.param(
            {"org": [team("data"), repo("web")], "data": []},
            {"org": [team("data")], "data": [repo("web")]},
            ["mark web as acme/data web"],
            id="the org hands a repo to a team",
        ),
        pytest.param(
            ETL_IN_DATA,
            {"org": [*TEAMS, repo("etl")], "data": [], "docs": []},
            ["mark etl as acme etl"],
            id="the org takes a repo back",
        ),
        pytest.param(
            ETL_IN_DATA,
            {"org": TEAMS, "data": [], "docs": [repo("etl")]},
            ["mark etl as acme/docs etl"],
            id="one team hands a repo to another",
        ),
        pytest.param(
            ETL_IN_DATA,
            ETL_IN_DATA | {"data": [repo("etl", "pipeline", "etl")]},
            ["update etl {'name': 'pipeline'}"],
            id="a team renames its repo",
        ),
        pytest.param(
            ETL_IN_DATA,
            {"org": TEAMS, "data": [], "docs": [repo("pipeline", "pipeline", "etl")]},
            ["mark etl as acme/docs pipeline", "update etl {'name': 'pipeline'}"],
            id="a repo changes file, handle and name at once",
        ),
        pytest.param(
            {"org": [*TEAMS, repo("web")], "data": [repo("etl")], "docs": [repo("guide")]},
            {"org": [*TEAMS, repo("guide")], "data": [repo("web")], "docs": [repo("etl")]},
            ["mark web as acme/data web", "mark etl as acme/docs etl", "mark guide as acme guide"],
            id="three files each hand a repo to the next",
        ),
        pytest.param(
            {"org": [team("data"), team("ml")], "data": [], "ml": [repo("models")]},
            {"org": [team("data")], "data": [team("ml")], "ml": [repo("models")]},
            ["mark ml as acme/data ml", "mark models as acme/data/ml models"],
            id="a team moves below another, and its repos with it",
        ),
        pytest.param(
            {"org": [team("data")], "data": [team("ml")], "ml": []},
            {"org": [team("ml")], "ml": [team("data")], "data": []},
            ["mark ml as acme ml", "mark data as acme/ml data"],
            id="a team and the one below it change places",
        ),
        pytest.param(
            ML_IN_DATA,
            {
                "org": [team("insights", "data")],
                "insights": [team("ml"), repo("etl")],
                "ml": [repo("models")],
            },
            [
                "mark data as acme insights",
                "mark ml as acme/insights ml",
                "mark models as acme/insights/ml models",
                "mark etl as acme/insights etl",
            ],
            id="a team's handle changes, and so the node of everything below it",
        ),
        pytest.param(
            ML_IN_DATA,
            ML_IN_DATA | {"org": [team("data", "insights", "data")]},
            ["update data {'name': 'insights'}"],
            id="a team's repo is renamed on GitHub, which changes nothing below it",
        ),
        pytest.param(
            ETL_IN_DATA,
            {
                "org": [
                    repo(
                        "data",
                        config=written("repository_config", "data", repositories=[repo("etl")]),
                    ),
                    team("docs"),
                ],
                "docs": [],
            },
            [],
            id="what a team's file says is written in the org's, which changes nothing",
        ),
    ],
)
def test_a_repo_that_moves_is_the_same_repo_and_nothing_else_is_planned(
    org: Org, before: Files, after: Files, planned: list[str]
) -> None:
    org.run(before)
    ids = org.ids
    assert sorted(org.run(after)) == sorted(planned)
    assert set(org.ids.values()) == set(ids.values())
    assert org.run(after) == []


@pytest.mark.parametrize(
    ("after", "planned"),
    [
        pytest.param(
            ML_IN_DATA | {"data": [team("ml")]},
            ["archive etl"],
            id="a repo is dropped from a team's file",
        ),
        pytest.param(
            {"org": []},
            ["archive data", "archive ml", "archive models", "archive etl"],
            id="a team is dropped, and so everything below it",
        ),
        pytest.param(
            {"org": [repo("data")]},
            ["archive ml", "archive models", "archive etl"],
            id="a team's repo stays, without its file",
        ),
        pytest.param(
            {"org": [team("ml")], "ml": [repo("models")]},
            [
                "mark ml as acme ml",
                "mark models as acme/ml models",
                "archive data",
                "archive etl",
            ],
            id="a team is dropped, but one below it moves out",
        ),
    ],
)
def test_only_what_no_file_declares_any_more_is_archived(
    org: Org, after: Files, planned: list[str]
) -> None:
    org.run(ML_IN_DATA)
    ids = org.ids
    assert sorted(org.run(after)) == sorted(planned)
    assert org.ids == ids
    assert org.run(after) == []


def test_an_archived_repo_another_team_declares_is_brought_back_as_that_teams(org: Org) -> None:
    org.run(ETL_IN_DATA)
    ids = org.ids
    org.run({"org": TEAMS, "data": [], "docs": []})
    back = {"org": TEAMS, "data": [], "docs": [repo("etl")]}
    assert org.run(back) == ["mark etl as acme/docs etl", "restore etl"]
    assert org.ids == ids
    assert org.run(back) == []


def test_a_team_giving_its_repo_a_new_name_without_the_old_gets_a_new_one(org: Org) -> None:
    org.run(ETL_IN_DATA)
    ids = org.ids
    after: Files = {"org": TEAMS, "data": [repo("etl", "pipeline")], "docs": []}
    assert org.run(after) == ["archive etl", "create pipeline as acme/data etl"]
    assert org.ids["etl"] == ids["etl"]
    assert org.run(after) == []


def test_a_team_declaring_a_repo_no_tree_marks_claims_it(tmp_path: Path) -> None:
    live = live_state(acme={"members": [OWNER], "repos": [{"id": 7, "name": "etl"}]})
    org = Org(runner_repo(tmp_path, live=live))
    assert "mark etl as acme/data etl" in org.run(ETL_IN_DATA)
    assert org.ids["etl"] == 7
    assert org.run(ETL_IN_DATA) == []


def test_while_a_teams_file_is_broken_the_rest_is_made_but_nothing_moves_or_is_archived(
    org: Org,
) -> None:
    org.run(
        {"org": [*TEAMS, repo("web"), repo("old"), repo("v1")], "data": [], "docs": [repo("a")]}
    )
    after = {
        "org": [*TEAMS, repo("v1", "v2")],
        "data": [repo("web"), repo("new")],
        "docs": [repo("a")],
    }
    broken = org.plan(after | {"docs": BROKEN})
    assert operations(broken) == ["create new as acme/data new"]
    assert errors(broken) == {
        ("acme/docs", "unknown_field"),
        ("acme/data", "move_waiting"),
        ("acme", "replacement_waiting"),
    }
    org.apply()
    assert sorted(org.run(after)) == [  # once it's fixed, all that waited is done
        "archive old",
        "archive v1",
        "create v2 as acme v1",
        "mark web as acme/data web",
    ]
    assert org.run(after) == []


@pytest.mark.parametrize(
    ("before", "after", "found"),
    [
        pytest.param(
            {"org": [*TEAMS, repo("web")], "data": [], "docs": []},
            {"org": [*TEAMS, repo("web")], "data": [repo("web")], "docs": []},
            {("acme/data", "name_claimed_twice")},
            id="a team declares the org's repo",
        ),
        pytest.param(
            ETL_IN_DATA,
            ETL_IN_DATA | {"docs": [repo("mine", "mine", "etl")]},
            {("acme/docs", "name_claimed_twice")},
            id="a team lists another team's repo as a former name",
        ),
        pytest.param(
            {"org": [team("data"), repo("api", "v1")], "data": []},
            {"org": [team("data"), repo("api", "v2")], "data": [repo("api", "v1")]},
            {("acme/data", "name_claimed_twice"), ("acme", "replacement_waiting")},
            id="a repo is handed to a team while another takes its handle",
        ),
        pytest.param(
            {"org": TEAMS, "data": [repo("api", "a")], "docs": [repo("api", "b")]},
            {"org": TEAMS, "data": [repo("api", "b")], "docs": [repo("api", "a")]},
            {("acme/data", "name_claimed_twice"), ("acme/docs", "name_claimed_twice")},
            id="two teams swap repos that have one handle",
        ),
    ],
)
def test_a_repo_two_objects_could_mean_is_left_as_it_is_with_an_error(
    org: Org, before: Files, after: Files, found: set[tuple[str, str]]
) -> None:
    org.run(before)
    planned = org.plan(after)
    assert (operations(planned), errors(planned)) == ([], found)


@pytest.mark.parametrize("done", range(6))
def test_an_apply_that_stops_anywhere_is_finished_by_the_next_run(org: Org, done: int) -> None:
    org.run({"org": [*TEAMS, repo("web"), repo("old")], "data": [team("ml")], "docs": [], "ml": []})
    ids = org.ids
    after = {
        "org": TEAMS,
        "data": [repo("site", "site", "web"), repo("new")],
        "docs": [team("ml")],
        "ml": [],
    }
    planned = operations(org.plan(after))
    assert planned == [
        "mark web as acme/data site",
        "update web {'name': 'site'}",
        "create new as acme/data new",
        "mark ml as acme/docs ml",
        "archive old",
    ]
    edited_plan(org.on_disk.plan, lambda plan: plan.update(operations=plan["operations"][:done]))
    org.apply()
    assert org.run(after) == planned[done:]
    assert (org.ids["site"], org.ids["ml"], org.ids["old"]) == (ids["web"], ids["ml"], ids["old"])
    assert org.run(after) == []
