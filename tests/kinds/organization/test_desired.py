"""What an org wants of GitHub: its members, by account, each an owner or a plain member."""

from typing import Any

from tests.support.walk import built, written

from treepos.core.paths import NodePath
from treepos.framework.tree import TreeContext, Wanted
from treepos.github.mark_properties.model import MarkProperties
from treepos.github.mark_properties.object_type import MARK_PROPERTIES_TYPE
from treepos.github.org_member.model import OrgMember
from treepos.github.org_member.object_type import ORG_MEMBER_TYPE
from treepos.github.organization.model import Org
from treepos.github.organization.object_type import ORG_TYPE
from treepos.kinds.organization.desired import desired


def account(handle: str, id: int, **spec: Any) -> dict[str, Any]:
    return written("account", handle, host="github.com", id=id, **spec)


PEOPLE = written(
    "people",
    "acme-people",
    accounts=[account("will", 1), account("alice", 2, aliases=["ally"]), account("bob", 3)],
    retired=[account("hank", 9)],
)


def wanted(people: dict[str, Any] | None = PEOPLE, **fields: Any) -> list[Wanted[Any]]:
    github = {"login": "acme", "owners": ["will"], "members": ["will"]} | fields.pop("github", {})
    org = {"github": github, "break_glass": ["will"]} | fields
    if people is not None:
        org["people"] = people
    tree, findings = built(written("organization", "acme", **org))
    assert findings == []
    assert tree is not None
    return [w for w in desired(tree, TreeContext(tree=tree)) if w.type is ORG_MEMBER_TYPE]


def members(**fields: Any) -> list[tuple[int, str]]:
    return [(w.model.account, w.model.role) for w in wanted(**fields)]


def test_each_member_is_wanted_in_the_orgs_node_an_owner_as_an_owner() -> None:
    assert wanted(github={"members": ["will", "bob"]}) == [
        Wanted(ORG_MEMBER_TYPE, OrgMember(1, "owner"), NodePath(("acme",))),
        Wanted(ORG_MEMBER_TYPE, OrgMember(3, "member"), NodePath(("acme",))),
    ]


def test_members_are_accounts_each_once_in_the_order_first_named() -> None:
    assert members(github={"members": ["bob", "will", "alice", "ally"]}) == [
        (3, "member"),
        (1, "owner"),
        (2, "member"),
    ]


def test_the_excluded_the_suspended_and_the_retired_arent_members() -> None:
    github = {"members": ["will", "alice", "bob", "hank"], "exclude_members": ["ally"]}
    assert members(github=github, suspended=[3]) == [(1, "owner")]


def test_with_no_registry_nothing_is_wanted_as_its_errors_hold_the_org() -> None:
    assert wanted(people=None) == []


def test_the_org_wants_itself_and_treeposs_mark_properties_in_its_node() -> None:
    tree, _ = built(
        written(
            "organization",
            "acme",
            github={"login": "acme", "owners": ["will"]},
            break_glass=["will"],
            people=PEOPLE,
        )
    )
    assert tree is not None
    wanted = [w for w in desired(tree, TreeContext(tree=tree)) if w.type is MARK_PROPERTIES_TYPE]
    assert wanted == [Wanted(MARK_PROPERTIES_TYPE, MarkProperties(), NodePath(("acme",)))]
    orgs = [w for w in desired(tree, TreeContext(tree=tree)) if w.type is ORG_TYPE]
    assert orgs == [Wanted(ORG_TYPE, Org(), NodePath(("acme",)))]
