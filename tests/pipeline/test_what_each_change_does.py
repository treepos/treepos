"""What each change to an org's repos does: every row of the tables in docs/changes.md, in its
words, once with every file right and once while another team's file is broken.

The org starts with four files: its own, and those of the teams data, ml, which is below data, and
docs, whose file is the one that's broken. Each row's plan is made and applied for real. Where a
file was broken, it's then put right, and the org ends up as it does where none ever was."""

import re
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

import pytest
from tests.support.org_files import Files, OrgFiles, broken, findings, operations, repo, team
from tests.support.runner_repo import runner_repo

DOCS = Path(__file__).parents[2] / "docs" / "changes.md"

BEFORE: Files = {
    "org": [team("data"), team("docs"), repo("web")],
    "data": [team("ml"), repo("etl")],
    "ml": [repo("models")],
    "docs": [repo("guide")],
}


def nothing_by_hand(org: OrgFiles) -> None:
    pass


@dataclass(frozen=True)
class Does:
    """What one run does, and says: each finding as its node and its code."""

    plans: list[str] = field(default_factory=list[str])
    says: list[tuple[str, str]] = field(default_factory=list[tuple[str, str]])


@dataclass(frozen=True)
class Row:
    change: str
    files: Files  # the files it changes
    does: Does
    while_broken: Does | None = None  # if it differs
    earlier: Files = field(default_factory=dict[str, str])  # a change applied before it
    by_hand: Callable[[OrgFiles], None] = nothing_by_hand  # what's done on GitHub before it


WAITS = "owner_change_waiting"

NAMES = [
    Row(
        "you change a repo's handle",
        {"org": [team("data"), team("docs"), repo("site", "web")]},
        Does(["mark web as org/site"]),
    ),
    Row(
        "you change the handle of a team's repo",
        {
            "org": [team("insights", "data"), team("docs"), repo("web")],
            "insights": [team("ml"), repo("etl")],
        },
        Does(["mark data as org/insights"]),
    ),
    Row(
        "you change a repo's GitHub name, with the old one in previously",
        {"data": [team("ml"), repo("etl", "pipeline", "etl")]},
        Does(["rename etl to pipeline"]),
    ),
    Row(
        "you change a repo's GitHub name, without the old one in previously",
        {"data": [team("ml"), repo("etl", "pipeline")]},
        Does(says=[("acme/data", "name_changed")]),
    ),
    Row(
        "someone renames a repo on GitHub",
        {},
        Does(says=[("acme/data", "name_changed")]),
        by_hand=lambda org: org.rename("etl", "pipeline"),
    ),
    Row(
        "you change both a repo's handle and its GitHub name, without previously",
        {"data": [team("ml"), repo("pipeline")]},
        Does(["create pipeline as data/pipeline", "archive etl"], [("acme/data", "repo_replaced")]),
        Does(["create pipeline as data/pipeline"], [("acme/data", "repo_replaced")]),
    ),
    Row(
        "you change the GitHub name of a team's repo, with the old one in previously",
        {"org": [team("data", "insights", "data"), team("docs"), repo("web")]},
        Does(["rename data to insights"]),
    ),
]

PLACES = [
    Row(
        "you move a repo's entry to another file",
        {"org": [team("data"), team("docs")], "data": [team("ml"), repo("etl"), repo("web")]},
        Does(["mark web as data/web"]),
        Does(says=[("acme/data", WAITS)]),
    ),
    Row(
        "you move a team's entry to another file",
        {
            "org": [team("data"), team("docs"), repo("web"), team("ml")],
            "data": [repo("etl")],
            "ml": [repo("models"), repo("notebooks")],
        },
        Does(["mark ml as org/ml", "create notebooks as ml/notebooks"]),
        Does(says=[("acme", WAITS)]),
    ),
]

ENTRIES = [
    Row(
        "you add an entry, and no repo has its name",
        {"ml": [repo("models"), repo("notebooks")]},
        Does(["create notebooks as ml/notebooks"]),
    ),
    Row(
        "you add an entry for a repo treepos doesn't manage",
        {"ml": [repo("models"), repo("notebooks")]},
        Does(["mark notebooks as ml/notebooks"], [("acme/data/ml", "repo_claimed")]),
        by_hand=lambda org: org.make("notebooks"),
    ),
    Row(
        "you add an entry for a repo treepos archived",
        {"org": [team("data"), team("docs")], "ml": [repo("models"), repo("web")]},
        Does(["mark web as ml/web", "restore web"], [("acme/data/ml", "repo_claimed")]),
        earlier={"org": [team("data"), team("docs")]},
    ),
    Row(
        "you remove a repo's entry",
        {"data": [team("ml")]},
        Does(["archive etl"]),
        Does(),
    ),
    Row(
        "you remove a team's entry",
        {"org": [team("docs"), repo("web")]},
        Does(["archive data", "archive etl", "archive ml", "archive models"]),
        Does(),
    ),
]

CONFLICTS = [
    Row(
        "two entries in one file have one GitHub name",
        {
            "org": [team("data"), team("docs"), repo("web"), repo("api")],
            "data": [team("ml"), repo("etl"), repo("pipeline", "etl")],
            "ml": [repo("models"), repo("notebooks")],
        },
        Does(["create api as org/api"], [("acme/data", "name_claimed_twice")]),
    ),
    Row(
        "two entries in one file have one handle",
        {
            "org": [team("data"), team("docs"), repo("web"), repo("api")],
            "data": [team("ml"), repo("etl"), repo("etl", "pipeline")],
        },
        Does(["create api as org/api"], [("acme/data", "duplicate_entry")]),
    ),
    Row(
        "you add an entry for a repo another file owns and lists",
        {
            "org": [team("data"), team("docs"), repo("web"), repo("mine", "models")],
            "ml": [repo("models"), repo("notebooks")],
        },
        Does(says=[("acme", "name_claimed_twice")]),
    ),
    Row(
        "two files add an entry for one new repo, and one file is above the other",
        {
            "data": [team("ml"), repo("etl"), repo("new")],
            "ml": [repo("models"), repo("new")],
        },
        Does(["create new as data/new"], [("acme/data/ml", "name_claimed_twice")]),
    ),
    Row(
        "two files add an entry for one new repo, and neither is above the other",
        {
            "org": [team("data"), team("docs"), repo("web"), team("ops")],
            "data": [team("ml"), repo("etl"), repo("new")],
            "ops": [repo("new")],
        },
        Does(says=[("acme/data", "name_claimed_twice"), ("acme/ops", "name_claimed_twice")]),
    ),
]

ROWS = [pytest.param(row, id=row.change) for row in (*NAMES, *PLACES, *ENTRIES, *CONFLICTS)]


def started(folder: Path, row: Row) -> OrgFiles:
    """The org as it is before the row's change, in `folder`."""
    folder.mkdir()
    org = OrgFiles(runner_repo(folder))
    org.run(BEFORE)
    if row.earlier:
        org.run({**BEFORE, **row.earlier})
    row.by_hand(org)
    return org


def does(org: OrgFiles, files: Files) -> Does:
    """What a run of the tree in `files` does, applied."""
    plan = org.plan(files)
    org.apply()
    return Does(sorted(operations(plan)), sorted(findings(plan)))


@pytest.mark.parametrize("row", ROWS)
def test_with_every_file_right(tmp_path: Path, row: Row) -> None:
    org = started(tmp_path / "org", row)
    after = {**BEFORE, **row.files}
    assert does(org, after) == Does(sorted(row.does.plans), sorted(row.does.says))
    assert does(org, after).plans == []  # and nothing is left to do


@pytest.mark.parametrize("row", ROWS)
def test_while_another_teams_file_is_broken_and_once_its_put_right(
    tmp_path: Path, row: Row
) -> None:
    org, never_broken = (started(tmp_path / name, row) for name in ("org", "never-broken"))
    after = {**BEFORE, **row.files}
    expected = row.while_broken or row.does
    found = does(org, {**after, "docs": broken("docs")})
    assert found == Does(
        sorted(expected.plans), sorted([*expected.says, ("acme/docs", "unknown_field")])
    )
    does(org, after)
    does(never_broken, after)
    assert org.repos == never_broken.repos


BROKEN_OWNER = "you add an entry for a repo a broken file owns"  # it has a test of its own


def test_the_docs_give_every_row_and_no_other() -> None:
    tables = re.findall(r"^\| (You|Two|Someone)( [^|]*) \|", DOCS.read_text("utf-8"), re.M)
    given = [f"{first.lower()}{rest.replace('`', '')}" for first, rest in tables]
    rows = (*NAMES, *PLACES, *ENTRIES, *CONFLICTS)
    assert given == [*(row.change for row in rows), BROKEN_OWNER]


def test_you_add_an_entry_for_a_repo_a_broken_file_owns(tmp_path: Path) -> None:
    org = OrgFiles(runner_repo(tmp_path))
    org.run(BEFORE)
    repos = org.repos
    after: Files = {**BEFORE, "ml": [repo("models"), repo("mine", "guide"), repo("notebooks")]}

    waiting = does(org, {**after, "docs": broken("docs")})
    assert waiting.plans == ["create notebooks as ml/notebooks"]
    assert ("acme/data/ml", "owner_change_waiting") in waiting.says

    assert does(org, after) == Does(says=[("acme/data/ml", "name_claimed_twice")])
    assert org.repos["guide"] == repos["guide"]

    given_up = {**after, "docs": []}
    assert does(org, given_up).plans == ["mark guide as ml/mine"]
