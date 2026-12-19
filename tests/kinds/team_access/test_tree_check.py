"""A team's access's rule that needs the whole tree: the team it names is declared at its node or
above."""

from typing import Any

from tests.support.stub_kinds import kinds
from tests.support.trees import team
from tests.support.walk import built_ok, written

from treepos.framework.tree import TreeContext
from treepos.kinds.team import TEAM
from treepos.kinds.team_access import TEAM_ACCESS
from treepos.kinds.team_access.tree_check import tree_check

KINDS = kinds(TEAM_ACCESS, TEAM)


def repo(handle: str, *granted: str, teams: tuple[dict[str, Any], ...] = ()) -> dict[str, Any]:
    """Repo `handle`, giving each team `granted` write, and declaring `teams` in its config."""
    access = [written("team_access", github={"team": t, "role": "write"}) for t in granted]
    config = written(
        "repository_config", handle, github={"access": {"teams": access}}, teams=list(teams)
    )
    return written("repository", handle, config=config)


def problems(*repos: dict[str, Any], teams: tuple[dict[str, Any], ...] = ()) -> list[str]:
    """Where each problem is, and its code, in an org with these teams and repos."""
    org = written("organization", "acme", teams=list(teams), repositories=list(repos))
    ctx = TreeContext(tree=built_ok(org, KINDS))
    return [
        f"{p.at} {p.code.value}" for a in ctx.of_kind("team_access") for p in tree_check(a, ctx)
    ]


def test_a_team_the_org_declares_may_be_given_access_to_any_repo_below() -> None:
    assert problems(repo("api", "Devs"), teams=(team("devs"),)) == []


def test_a_team_the_repos_own_config_declares_may_be_given_access_to_it() -> None:
    assert problems(repo("api", "qa", teams=(team("qa"),))) == []


def test_a_team_no_node_declares_is_an_error() -> None:
    assert problems(repo("api", "devs")) == ["spec.github.team team_direction"]


def test_a_siblings_team_is_the_same_error() -> None:
    assert problems(repo("web", teams=(team("qa"),)), repo("api", "qa")) == [
        "spec.github.team team_direction"
    ]


def test_a_descendants_team_is_the_same_error() -> None:
    etl = written(
        "repository", "etl", config=written("repository_config", "etl", teams=[team("qa")])
    )
    access = written("team_access", github={"team": "qa", "role": "read"})
    config = written(
        "repository_config", "platform", github={"access": {"teams": [access]}}, repositories=[etl]
    )
    platform = written("repository", "platform", config=config)
    assert problems(platform) == ["spec.github.team team_direction"]
