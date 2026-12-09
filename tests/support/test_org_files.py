"""An org as its files, planned and applied, and changed on GitHub by hand."""

from pathlib import Path

import pytest

from tests.support.org_files import OrgFiles, broken, findings, operations, repo, team
from tests.support.runner_repo import runner_repo

TREE = {"org": [team("data"), repo("web", "site", "web")], "data": [repo("etl")]}


@pytest.fixture
def org(tmp_path: Path) -> OrgFiles:
    return OrgFiles(runner_repo(tmp_path))


def test_a_tree_is_planned_from_its_files_each_teams_the_config_of_its_repo(org: OrgFiles) -> None:
    assert operations(org.plan(TREE)) == [
        "create data as org/data",
        "create etl as data/etl",
        "create site as org/web",
    ]
    assert org.repos == {}  # planned, not applied


def test_a_run_applies_what_it_plans_to_the_live_state_the_next_one_reads(org: OrgFiles) -> None:
    assert len(org.run(TREE)) == 3
    assert set(org.ids) == {"data", "etl", "site"}
    assert org.run(TREE) == []


def test_a_file_left_out_is_gone_and_a_broken_one_is_an_error_at_its_node(org: OrgFiles) -> None:
    org.run(TREE)
    assert findings(org.plan(TREE | {"data": broken("data")})) == [("acme/data", "unknown_field")]
    assert findings(org.plan({"org": TREE["org"]})) == [("acme/data", "ref_unreadable")]


def test_github_is_changed_by_hand(org: OrgFiles) -> None:
    org.run(TREE)
    before = org.ids
    org.rename("site", "blog")
    org.make("stray")
    org.delete("etl")
    assert org.ids["blog"] == before["site"]
    assert set(org.ids) == {"data", "blog", "stray"}
    assert org.repos["stray"].marks is None
