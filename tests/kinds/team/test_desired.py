"""What a team wants of GitHub: a GitHub team, with GitHub's defaults made explicit."""

from typing import Any

from tests.support.walk import built, written

from treepos.core.paths import NodePath
from treepos.framework.built import Built
from treepos.framework.tree import TreeContext, Wanted
from treepos.github.team.model import Team
from treepos.github.team.object_type import TEAM_TYPE
from treepos.kinds.team.desired import desired


def team(name: str, **github: Any) -> dict[str, Any]:
    previously = github.pop("previously", None)
    spec: dict[str, Any] = {"github": {"name": name} | github}
    if previously is not None:
        spec["previously"] = previously
    return written("team", name.lower().replace(" ", "-"), **spec)


def wanted(*teams: dict[str, Any]) -> list[Wanted[Any]]:
    org = written(
        "organization",
        "acme",
        github={"login": "acme", "owners": ["will"]},
        break_glass=["will"],
        teams=list(teams),
    )
    tree, findings = built(org)
    assert findings == []
    assert tree is not None
    each: list[Built] = [child.built for child in tree.children]
    return [w for t in each for w in desired(t, TreeContext(tree=tree))]


def test_a_team_wants_its_github_team_in_its_node() -> None:
    [only] = wanted(team("Platform Devs"))
    assert only == Wanted(
        TEAM_TYPE, Team(name="Platform Devs", privacy="secret"), NodePath(("acme",))
    )


def test_a_team_with_a_parent_names_it_by_slug_and_is_closed() -> None:
    _, child = wanted(team("Engineering"), team("devs", parent="Engineering"))
    assert child.model == Team(name="devs", privacy="closed", parent="engineering")


def test_a_child_names_its_parent_as_github_compares_names() -> None:
    parent, child = wanted(team("Platform Eng"), team("devs", parent="PLATFORM  eng"))
    assert (child.model.parent, parent.model.privacy) == ("platform-eng", "closed")


def test_a_team_with_a_child_is_closed_by_default() -> None:
    parent, _ = wanted(team("Engineering"), team("devs", parent="Engineering"))
    assert parent.model.privacy == "closed"


def test_a_privacy_written_is_kept() -> None:
    [only] = wanted(team("devs", privacy="closed"))
    assert only.model.privacy == "closed"


def test_a_team_with_no_former_names_is_under_none() -> None:
    [only] = wanted(team("devs"))
    assert only.former == ()


def test_its_former_names_are_the_slugs_a_live_team_may_still_be_under() -> None:
    [only] = wanted(team("Developers", previously=["Devs", "dev team"]))
    assert only.former == ("devs", "dev-team")
