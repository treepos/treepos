"""A team's rule that needs the whole tree: its parent is declared, at its node or above, and isn't
secret, by what it writes or by GitHub's default."""

from typing import Any

import pytest
from tests.support.stub_kinds import kinds
from tests.support.trees import team
from tests.support.walk import built_ok, written

from treepos.framework.problem import Problem
from treepos.framework.tree import TreeContext
from treepos.kinds.team import TEAM
from treepos.kinds.team.tree_check import tree_check

KINDS = kinds(TEAM)


def repo(handle: str, *teams: dict[str, Any]) -> dict[str, Any]:
    config = written("repository_config", handle, teams=list(teams))
    return written("repository", handle, config=config)


def checked(
    *teams: dict[str, Any], repos: tuple[dict[str, Any], ...] = ()
) -> list[tuple[str, Problem]]:
    """Each problem in an org with these teams and repos, with the handle of the team it's on."""
    org = written("organization", "acme", teams=list(teams), repositories=list(repos))
    ctx = TreeContext(tree=built_ok(org, KINDS))
    return [(str(t.placed.handle), p) for t in ctx.of_kind("team") for p in tree_check(t, ctx)]


def problems(
    *teams: dict[str, Any], repos: tuple[dict[str, Any], ...] = ()
) -> list[tuple[str, str, str]]:
    return [(on, str(p.at), p.code.value) for on, p in checked(*teams, repos=repos)]


def test_a_team_and_its_declared_parent_pass() -> None:
    assert problems(team("eng", privacy="closed"), team("devs", parent="ENG")) == []


def test_a_parent_with_a_parent_of_its_own_is_closed_by_default_so_may_be_one() -> None:
    eng, devs = team("eng", privacy="closed"), team("devs", parent="eng")
    assert problems(eng, devs, team("leads", parent="devs")) == []


def test_a_parent_no_team_in_the_tree_declares_is_an_error() -> None:
    assert problems(team("devs", parent="eng")) == [
        ("devs", "spec.github.parent", "team_direction")
    ]


@pytest.mark.parametrize("written", ["secret", None], ids=["written", "by default"])
@pytest.mark.parametrize("below", [False, True], ids=["in its own node", "in a node above"])
def test_a_secret_parent_is_the_same_error_as_one_that_isnt_there(
    below: bool, written: str | None
) -> None:
    privacy: dict[str, Any] = {} if written is None else {"privacy": written}
    devs, eng = team("devs", parent="eng"), team("eng", **privacy)
    teams, repos = ((), (repo("platform", devs),)) if below else ((devs,), ())
    missing = checked(*teams, repos=repos)
    assert [on for on, _ in missing] == ["devs"]
    assert checked(eng, *teams, repos=repos) == missing


def test_a_team_nests_under_its_own_nodes_teams_or_a_node_aboves() -> None:
    eng = team("eng", privacy="closed")
    assert problems(eng, repos=(repo("platform", team("devs", parent="eng")),)) == []


def test_a_team_never_nests_under_a_descendants_or_a_siblings_team() -> None:
    devs = team("devs", privacy="closed")
    below = problems(team("eng", parent="devs"), repos=(repo("platform", devs),))
    assert below == [("eng", "spec.github.parent", "team_direction")]
    beside = problems(repos=(repo("a", devs), repo("b", team("web", parent="devs"))))
    assert beside == [("web", "spec.github.parent", "team_direction")]
