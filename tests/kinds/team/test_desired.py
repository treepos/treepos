"""What a team wants of GitHub: a GitHub team, with GitHub's defaults made explicit."""

from typing import Any

from tests.support.walk import built, written

from treepos.core.paths import NodePath
from treepos.framework.built import Built
from treepos.framework.tree import TreeContext, Wanted
from treepos.github.team.model import Team
from treepos.github.team.object_type import TEAM_TYPE
from treepos.github.team_member.model import TeamMember
from treepos.github.team_member.object_type import TEAM_MEMBER_TYPE
from treepos.kinds.team.desired import desired


def account(handle: str, id: int, **spec: Any) -> dict[str, Any]:
    return written("account", handle, host="github.com", id=id, **spec)


PEOPLE = written(
    "people",
    "acme-people",
    accounts=[account("will", 1), account("alice", 2, aliases=["ally"]), account("bob", 3)],
    retired=[account("hank", 9)],
)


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


def test_a_teams_provider_settings_are_wanted_as_written_and_the_rest_left_alone() -> None:
    [only] = wanted(team("devs", description="The devs"))
    assert (only.model.description, only.model.notification_setting) == ("The devs", None)


def test_a_team_with_no_former_names_is_under_none() -> None:
    [only] = wanted(team("devs"))
    assert only.former == ()


def test_its_former_names_are_the_slugs_a_live_team_may_still_be_under() -> None:
    [only] = wanted(team("Developers", previously=["Devs", "dev team"]))
    assert only.former == ("devs", "dev-team")


def listing(members: list[str], exclude: list[str] | None = None) -> dict[str, Any]:
    spec = {"members": members, "exclude": exclude or []}
    return {"kind": "member_source/list", "spec": spec}


def with_people(*teams: dict[str, Any], suspended: tuple[int, ...] = ()) -> list[Wanted[Any]]:
    org = written(
        "organization",
        "acme",
        github={"login": "acme", "owners": ["will"], "members": ["will", "alice", "bob"]},
        break_glass=["will"],
        suspended=list(suspended),
        teams=list(teams),
        people=PEOPLE,
    )
    tree, findings = built(org)
    assert findings == []
    assert tree is not None
    each = [child.built for child in tree.children if child.built.placed.definition.name == "team"]
    return [w for t in each for w in desired(t, TreeContext(tree=tree))]


def test_a_teams_members_are_wanted_plain_in_its_node_by_its_slug() -> None:
    _, *members = with_people(team("Platform Devs", members=listing(["bob", "alice"])))
    assert members == [
        Wanted(TEAM_MEMBER_TYPE, TeamMember("platform-devs", 3), NodePath(("acme",))),
        Wanted(TEAM_MEMBER_TYPE, TeamMember("platform-devs", 2), NodePath(("acme",))),
    ]


def test_a_member_is_each_account_once_but_the_excluded_suspended_and_retired() -> None:
    members = listing(["will", "alice", "ally", "bob", "hank"], exclude=["bob"])
    _, *wanted_members = with_people(team("devs", members=members), suspended=(2,))
    assert [w.model.account for w in wanted_members] == [1]


def test_with_no_registry_a_team_wants_no_members() -> None:
    [only] = wanted(team("devs", members=listing(["will"])))
    assert only.type is TEAM_TYPE
