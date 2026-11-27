"""A team's rules that need the whole tree: its parent is declared, and a parent is closed."""

from typing import Any

from tests.support.walk import built, written

from treepos.framework.tree import TreeContext
from treepos.kinds.team.tree_check import tree_check


def team(name: str, **github: Any) -> dict[str, Any]:
    return written("team", name.lower(), github={"name": name} | github)


def repo(handle: str, *teams: dict[str, Any]) -> dict[str, Any]:
    config = written("repository_config", handle, teams=list(teams))
    return written("repository", handle, github={"name": handle}, config=config)


def problems(
    *teams: dict[str, Any], repos: tuple[dict[str, Any], ...] = ()
) -> list[tuple[str, str, str]]:
    org = written(
        "organization",
        "acme",
        github={"login": "acme", "owners": ["will"]},
        break_glass=["will"],
        teams=list(teams),
        repositories=list(repos),
    )
    tree, findings = built(org)
    assert (findings, tree is not None) == ([], True)
    assert tree is not None
    ctx = TreeContext(tree=tree)
    return [
        (str(t.placed.handle), str(p.at), p.code.value)
        for t in ctx.of_kind("team")
        for p in tree_check(t, ctx)
    ]


def test_a_team_and_its_declared_parent_pass() -> None:
    assert problems(team("eng"), team("devs", parent="ENG")) == []


def test_a_parent_no_team_in_the_tree_declares_is_an_error() -> None:
    assert problems(team("devs", parent="eng")) == [
        ("devs", "spec.github.parent", "team_direction")
    ]


def test_a_secret_team_with_a_child_is_refused_as_github_nests_no_secret_team() -> None:
    assert problems(team("eng", privacy="secret"), team("devs", parent="eng")) == [
        ("eng", "spec.github.privacy", "schema_invalid")
    ]


def test_a_team_nests_under_its_own_nodes_teams_or_a_node_aboves() -> None:
    assert problems(team("eng"), repos=(repo("platform", team("devs", parent="eng")),)) == []


def test_a_team_never_nests_under_a_descendants_or_a_siblings_team() -> None:
    below = problems(team("eng", parent="devs"), repos=(repo("platform", team("devs")),))
    assert below == [("eng", "spec.github.parent", "team_direction")]
    beside = problems(repos=(repo("a", team("devs")), repo("b", team("web", parent="devs"))))
    assert beside == [("web", "spec.github.parent", "team_direction")]
