"""Repos declared in teams' files, where several things change or go wrong at once. What one change
does by itself is `test_what_each_change_does.py`'s."""

from pathlib import Path
from typing import Any

import pytest
from tests.support.org_files import Files, OrgFiles, broken, findings, operations, repo, team
from tests.support.plans import edited_plan
from tests.support.runner_repo import runner_repo
from tests.support.walk import written

from treepos.core.codes import Code
from treepos.github.repository.owner import ORG, RepoOwner


@pytest.fixture
def org(tmp_path: Path) -> OrgFiles:
    return OrgFiles(runner_repo(tmp_path))


DEEP: Files = {
    "org": [team("a")],
    "a": [team("b"), repo("a1")],
    "b": [team("c"), repo("b1")],
    "c": [team("d"), repo("c1")],
    "d": [repo("d1")],
}


def test_repos_at_every_depth_are_made_in_one_run_each_owned_by_the_repo_above_it(
    org: OrgFiles,
) -> None:
    assert sorted(org.run(DEEP)) == [
        "create a as org/a",
        "create a1 as a/a1",
        "create b as a/b",
        "create b1 as b/b1",
        "create c as b/c",
        "create c1 as c/c1",
        "create d as c/d",
        "create d1 as d/d1",
    ]
    owners = {name: each.marks.owner for name, each in org.repos.items() if each.marks is not None}
    ids = {name: RepoOwner(id) for name, id in org.ids.items() if id is not None}
    assert owners["a"] == ORG
    assert {name: owners[name] for name in ("b", "c", "d", "d1")} == {
        "b": ids["a"],
        "c": ids["b"],
        "d": ids["c"],
        "d1": ids["d"],
    }
    assert org.run(DEEP) == []


TEAMS = [team("data"), team("docs")]
ETL_IN_DATA: Files = {"org": TEAMS, "data": [repo("etl")], "docs": []}


# --- several changes in one run ---------------------------------------------------------------


@pytest.mark.parametrize(
    ("before", "after", "planned"),
    [
        pytest.param(
            ETL_IN_DATA,
            {"org": TEAMS, "data": [], "docs": [repo("pipeline", "pipeline", "etl")]},
            ["mark etl as docs/pipeline", "rename etl to pipeline"],
            id="a repo changes file, handle and name",
        ),
        pytest.param(
            {"org": [*TEAMS, repo("web")], "data": [repo("etl")], "docs": [repo("guide")]},
            {"org": [*TEAMS, repo("guide")], "data": [repo("web")], "docs": [repo("etl")]},
            ["mark web as data/web", "mark etl as docs/etl", "mark guide as org/guide"],
            id="three files each hand a repo to the next",
        ),
        pytest.param(
            {"org": [team("data")], "data": [team("ml")], "ml": []},
            {"org": [team("ml")], "ml": [team("data")], "data": []},
            ["mark ml as org/ml", "mark data as ml/data"],
            id="a team and the one below it change places",
        ),
        pytest.param(
            DEEP,
            DEEP
            | {
                "org": [team("top", "first", "a")],
                "top": [team("b"), repo("a1", "a2", "a1")],
                "b": [repo("b1"), team("c", "C")],
            },
            ["mark a as org/top", "rename a to first", "rename a1 to a2", "rename c to C"],
            id="the top team's handle and name change, with names below it, one only its case",
        ),
        pytest.param(
            {"org": [team("data"), team("ml")], "data": [], "ml": [repo("models")]},
            {
                "org": [team("data")],
                "data": [team("ml")],
                "ml": [repo("weights", "weights", "models")],
            },
            ["mark ml as data/ml", "mark models as ml/weights", "rename models to weights"],
            id="a team moves, and a repo it declares changes handle and name",
        ),
        pytest.param(
            {"org": [team("data")], "data": [repo("etl")]},
            {"org": [team("new")], "new": [team("data")], "data": [repo("etl")]},
            ["create new as org/new", "mark data as new/data"],
            id="a team moves below one that's made in the same run",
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
def test_each_repo_is_the_same_repo_and_nothing_else_is_planned(
    org: OrgFiles, before: Files, after: Files, planned: list[str]
) -> None:
    org.run(before)
    ids = set(org.ids.values())
    assert sorted(org.run(after)) == sorted(planned)
    assert ids <= set(org.ids.values())
    assert org.run(after) == []


def test_a_team_is_dropped_but_one_below_it_moves_out(org: OrgFiles) -> None:
    org.run(DEEP)
    after = {"org": [team("c")], "c": DEEP["c"], "d": DEEP["d"]}
    assert sorted(org.run(after)) == [
        "archive a",
        "archive a1",
        "archive b",
        "archive b1",
        "mark c as org/c",
    ]
    assert org.run(after) == []


@pytest.mark.parametrize("done", range(7))
def test_an_apply_that_stops_anywhere_is_finished_by_the_next_run(org: OrgFiles, done: int) -> None:
    org.run({"org": [*TEAMS, repo("web"), repo("old")], "data": [team("ml")], "docs": [], "ml": []})
    ids = org.ids
    after = {
        "org": TEAMS,
        "data": [repo("site", "site", "web"), team("new")],
        "new": [repo("newer")],
        "docs": [team("ml")],
        "ml": [],
    }
    planned = operations(org.plan(after))
    assert planned == [
        "mark web as data/site",
        "rename web to site",
        "create new as data/new",
        "create newer as new/newer",
        "mark ml as docs/ml",
        "archive old",
    ]
    edited_plan(org.on_disk.plan, lambda plan: plan.update(operations=plan["operations"][:done]))
    org.apply()
    assert org.run(after) == planned[done:]
    assert (org.ids["site"], org.ids["ml"], org.ids["old"]) == (ids["web"], ids["ml"], ids["old"])
    assert org.run(after) == []


# --- names that changed on one side only ------------------------------------------------------


@pytest.mark.parametrize(
    ("after", "code"),
    [
        pytest.param(
            {"org": [repo("a", "y"), repo("b", "x")]},
            Code.NAME_CLAIMED_TWICE,
            id="two entries swap names",
        ),
        pytest.param(
            {"org": [repo("a", "y")]},
            Code.NAME_CHANGED,
            id="an entry is named as one that's dropped",
        ),
        pytest.param(
            {"org": [repo("a", "y", "x"), repo("b", "x", "y")]},
            Code.NAME_CLAIMED_TWICE,
            id="with the old names",
        ),
    ],
)
def test_a_name_another_repo_still_has_is_never_taken_from_it(
    org: OrgFiles, after: Files, code: Code
) -> None:
    org.run({"org": [repo("a", "x"), repo("b", "y")]})
    repos = org.repos
    plan = org.plan(after)
    assert operations(plan) == []
    assert {found for _, found in findings(plan)} == {code.value}
    org.apply()
    assert org.repos == repos


def test_a_renamed_team_repo_is_an_error_alone_and_what_its_file_declares_goes_on(
    org: OrgFiles,
) -> None:
    org.run(ETL_IN_DATA)
    org.rename("data", "insights")
    plan = org.plan({**ETL_IN_DATA, "data": [repo("etl"), repo("new")]})
    assert findings(plan) == [("acme", "name_changed")]
    assert operations(plan) == ["create new as data/new"]
    org.apply()
    assert org.repos["new"].marks is not None
    insights = org.ids["insights"]
    assert insights is not None
    assert org.repos["new"].marks.owner == RepoOwner(insights)


def test_a_repo_made_under_a_renamed_ones_old_name_isnt_taken_for_it(org: OrgFiles) -> None:
    org.run(ETL_IN_DATA)
    org.rename("etl", "moved")
    org.make("etl")
    repos = org.repos
    plan = org.plan(ETL_IN_DATA)
    assert (operations(plan), findings(plan)) == ([], [("acme/data", "name_changed")])
    assert org.repos == repos


# --- one team never gets another's repos ------------------------------------------------------


@pytest.mark.parametrize(
    "entry",
    [
        pytest.param(repo("data"), id="by its name"),
        pytest.param(repo("mine", "mine", "data"), id="by a former name"),
        pytest.param(repo("mine", "DATA"), id="by its name in another case"),
        pytest.param(
            repo("data", config=written("repository_config", "data", repositories=[repo("etl")])),
            id="by its name, with a config that lists what it owns",
        ),
    ],
)
def test_a_teams_own_repo_cant_be_claimed_nor_through_it_what_it_owns(
    org: OrgFiles, entry: dict[str, Any]
) -> None:
    org.run(ETL_IN_DATA)
    repos = org.repos
    attack: Files = {**ETL_IN_DATA, "docs": [entry]}
    plan = org.plan(attack)
    assert operations(plan) == []
    assert ("acme/docs", Code.NAME_CLAIMED_TWICE) in findings(plan)
    assert {node for node, _ in findings(plan)} <= {"acme/docs", "acme/docs/data"}
    org.apply()

    org.plan({**attack, "data": broken("data")})  # nor while data's file is broken
    org.apply()
    assert org.repos == repos


def test_a_team_whose_repo_moves_and_is_renamed_below_keeps_it_from_one_that_names_it(
    org: OrgFiles,
) -> None:
    org.run(
        {
            "org": [team("data"), team("docs"), team("ml")],
            "data": [],
            "docs": [],
            "ml": [repo("models")],
        }
    )
    repos = org.repos
    # in one run, ml moves below data, forgets previously on a rename, and docs names the old name
    after = {
        "org": TEAMS,
        "data": [team("ml")],
        "ml": [repo("models", "weights")],
        "docs": [repo("mine", "models")],
    }
    plan = org.plan(after)
    assert ("acme/docs", "name_claimed_twice") in findings(plan)
    org.apply()
    assert org.repos == repos
    without = org.plan(after | {"docs": []})
    assert operations(without) == ["mark ml as data/ml"]
    assert findings(without) == [("acme/data/ml", "name_changed")]


def test_a_team_repo_deleted_by_hand_is_made_again_and_owns_what_it_owned(org: OrgFiles) -> None:
    inline = written("repository_config", "data", repositories=[repo("etl")])
    tree = {"org": [repo("data", config=inline), team("docs")], "docs": []}
    org.run(tree)
    etl = org.ids["etl"]
    org.delete("data")

    contested = tree | {"docs": [repo("etl")]}
    assert {("acme/data", "name_claimed_twice"), ("acme/docs", "name_claimed_twice")} == set(
        findings(org.plan(contested))
    )
    waiting = org.plan(tree | {"docs": broken("docs")})
    assert operations(waiting) == ["create data as org/data"]
    assert ("acme/data", "owner_change_waiting") in findings(waiting)

    assert org.run(tree) == ["create data as org/data", "mark etl as data/etl"]
    assert org.ids["etl"] == etl
    assert org.run(tree) == []


def test_github_teams_a_waiting_teams_file_declares_wait_with_it(org: OrgFiles) -> None:
    org.run({"org": [team("data"), team("docs"), team("ml")], "data": [], "docs": [], "ml": []})
    declaring = written(
        "repository_config", "ml", teams=[written("team", "ml-devs", github={"name": "ml-devs"})]
    )
    moving = {
        "org": [repo("data", config=written("ref/file", "data", file="data.yaml")), team("docs")]
    }
    inline_ml = repo("ml", config=declaring)
    after: Files = moving | {"data": [inline_ml], "docs": broken("docs")}
    assert operations(org.plan(after)) == []
    assert operations(org.plan(after | {"docs": []})) == ["mark ml as data/ml", "create ml-devs"]
