"""What a team wants of GitHub: a GitHub team, with GitHub's defaults made explicit."""

from typing import Any

from tests.support.org import organization
from tests.support.people import people
from tests.support.repo import RUN
from tests.support.stub_kinds import kinds
from tests.support.trees import member_list, team
from tests.support.walk import built_ok

from treepos.core.paths import NodePath
from treepos.framework.tree import DesiredContext, Wanted
from treepos.github.team.nesting import privacy
from treepos.github.team.object_type import TEAM_TYPE
from treepos.github.team_member.model import TeamMember
from treepos.github.team_member.object_type import TEAM_MEMBER_TYPE
from treepos.kinds.account import ACCOUNT
from treepos.kinds.member_source.list import MEMBER_SOURCE_LIST
from treepos.kinds.organization import ORGANIZATION
from treepos.kinds.people import PEOPLE
from treepos.kinds.team import TEAM
from treepos.kinds.team.desired import desired

KINDS = kinds(TEAM, ORGANIZATION, PEOPLE, ACCOUNT, MEMBER_SOURCE_LIST)


def wanted(
    *teams: dict[str, Any], suspended: tuple[int, ...] = (), registry: bool = True
) -> list[Wanted[Any]]:
    with_people: dict[str, Any] = {"people": people()} if registry else {}
    tree = built_ok(
        organization(
            github={"members": ["will", "alice", "bob"]},
            teams=list(teams),
            suspended=list(suspended),
            **with_people,
        ),
        KINDS,
    )
    each = [child.built for child in tree.children if child.built.placed.definition.name == "team"]
    return [w for t in each for w in desired(t, DesiredContext(tree=tree, run=RUN))]


def test_a_team_wants_its_github_team_in_its_node() -> None:
    [only] = wanted(team("Platform Devs"))
    assert (only.type, only.node, only.model.name) == (
        TEAM_TYPE,
        NodePath(("acme",)),
        "Platform Devs",
    )


def test_a_team_with_a_parent_names_it_by_slug_and_takes_the_default_privacy() -> None:
    _, child = wanted(team("Engineering"), team("devs", parent="Engineering"))
    assert (child.model.parent, child.model.privacy) == (
        "engineering",
        privacy(None, parent="engineering"),
    )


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


def test_a_former_name_is_one_slug_once_and_never_the_name_now() -> None:
    [only] = wanted(team("Developers", previously=["Devs", "devs", "developers", "dev team"]))
    assert only.former == ("devs", "dev-team")


def test_a_teams_members_are_wanted_plain_in_its_node_by_its_slug() -> None:
    _, *members = wanted(team("Platform Devs", "bob", "alice"))
    assert members == [
        Wanted(TEAM_MEMBER_TYPE, TeamMember("platform-devs", 3), NodePath(("acme",))),
        Wanted(TEAM_MEMBER_TYPE, TeamMember("platform-devs", 2), NodePath(("acme",))),
    ]


def test_with_no_registry_a_team_wants_no_members() -> None:
    [only] = wanted(team("devs", members=member_list(["will"])), registry=False)
    assert only.type is TEAM_TYPE
