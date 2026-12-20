"""An org as its files, planned and applied, and changed on GitHub by hand."""

import json
from pathlib import Path

import pytest

from tests.support.github_state import OWNER, live_state
from tests.support.org_files import OrgFiles, broken, findings, operations, repo, team
from tests.support.runner_repo import acme, runner_repo
from tests.support.trees import team as github_team
from tests.support.walk import written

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


def test_a_repos_settings_are_changed_by_hand(org: OrgFiles) -> None:
    org.run(TREE)
    org.change("site", homepage="https://example.com", description="theirs")
    provider = org.repos["site"].provider
    assert (provider.homepage, provider.description) == ("https://example.com", "theirs")


def test_a_team_is_changed_and_deleted_by_hand(org: OrgFiles) -> None:
    org.run({"org": json.dumps(acme(teams=[github_team("devs"), github_team("ops")]))})
    org.change_team("devs", privacy="closed")
    org.delete_team("ops")
    assert {slug: each.privacy for slug, each in org.teams.items()} == {"devs": "closed"}


def test_a_ruleset_is_changed_and_deleted_by_hand(tmp_path: Path) -> None:
    org = OrgFiles(
        runner_repo(tmp_path, live=live_state(acme={"members": [OWNER], "plan": "team"}))
    )
    rules = [
        {"kind": "branch_rule", "spec": {"github": {"name": name, "patterns": [name]}}}
        for name in ("main", "release")
    ]
    org.run(
        {
            "org": [
                repo("web", config=written("repository_config", "web", github={"branches": rules}))
            ]
        }
    )
    org.change_ruleset("web", "treepos branch: main", include=("refs/heads/theirs",))
    org.delete_ruleset("web", "treepos branch: release")
    [(name, ruleset)] = org.rulesets["web"].items()
    assert (name, ruleset.include) == ("treepos branch: main", ("refs/heads/theirs",))
