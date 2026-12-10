"""What an org wants of GitHub: its members, by account, each an owner or a plain member."""

from typing import Any

from tests.support.org import organization
from tests.support.people import people
from tests.support.repo import RUN
from tests.support.walk import built_ok, written

from treepos.core.paths import NodePath
from treepos.framework.object_type import ObjectType
from treepos.framework.tree import DesiredContext, Wanted
from treepos.github.mark_properties.model import MarkProperties
from treepos.github.mark_properties.object_type import MARK_PROPERTIES_TYPE
from treepos.github.org_member.model import OrgMember
from treepos.github.org_member.object_type import ORG_MEMBER_TYPE
from treepos.github.organization.object_type import ORG_TYPE
from treepos.github.organization.provider import OrgProviderSettings
from treepos.kinds.organization.desired import desired


def wanted_of(org: dict[str, Any], type_: ObjectType[Any, Any]) -> list[Wanted[Any]]:
    tree = built_ok(org)
    return [w for w in desired(tree, DesiredContext(tree=tree, run=RUN)) if w.type is type_]


def members(*, registry: bool = True, **github: Any) -> list[Wanted[Any]]:
    with_people: dict[str, Any] = {"people": people()} if registry else {}
    org = organization(github={"members": ["will"]} | github, **with_people)
    return wanted_of(org, ORG_MEMBER_TYPE)


def accounts(**github: Any) -> list[tuple[int, str]]:
    return [(w.model.account, w.model.role) for w in members(**github)]


def test_each_member_is_wanted_in_the_orgs_node_an_owner_as_an_owner() -> None:
    assert members(members=["will", "bob"]) == [
        Wanted(ORG_MEMBER_TYPE, OrgMember(1, "owner"), NodePath(("acme",))),
        Wanted(ORG_MEMBER_TYPE, OrgMember(3, "member"), NodePath(("acme",))),
    ]


def test_its_members_are_those_it_names_less_those_it_excludes_in_the_order_first_named() -> None:
    names = {"members": ["bob", "will", "alice", "hank", "ally"], "exclude_members": ["alice"]}
    assert accounts(**names) == [(3, "member"), (1, "owner")]


def test_a_suspended_member_isnt_wanted() -> None:
    org = organization(github={"members": ["will", "alice"]}, people=people(), suspended=[2])
    assert [w.model.account for w in wanted_of(org, ORG_MEMBER_TYPE)] == [1]


def test_with_no_registry_nothing_is_wanted_as_its_errors_hold_the_org() -> None:
    assert members(registry=False) == []


def org_written(**github: Any) -> dict[str, Any]:
    """An org written out, as the tests of what it wants of GitHub are about its settings."""
    settings = {"login": "acme", "owners": ["will"]} | github
    return written("organization", "acme", github=settings, break_glass=["will"])


def test_the_org_wants_treeposs_mark_properties_in_its_node() -> None:
    assert wanted_of(org_written(), MARK_PROPERTIES_TYPE) == [
        Wanted(MARK_PROPERTIES_TYPE, MarkProperties(), NodePath(("acme",)))
    ]


def test_the_org_wants_itself_in_its_node() -> None:
    [org] = wanted_of(org_written(), ORG_TYPE)
    assert org.node == NodePath(("acme",))


def test_an_org_that_writes_no_base_permission_or_repo_creation_has_none_and_nobody_creating() -> (
    None
):
    [org] = wanted_of(org_written(), ORG_TYPE)
    assert (
        org.model.default_repository_permission,
        org.model.members_can_create_repositories,
        org.model.members_can_create_public_repositories,
        org.model.members_can_create_private_repositories,
    ) == ("none", False, False, False)


def test_the_org_wants_what_it_writes_and_leaves_its_other_settings_as_github_has_them() -> None:
    github = {
        "base_permission": "read",
        "members_can_create_repositories": True,
        "blog": "https://acme.test",
    }
    [org] = [w.model for w in wanted_of(org_written(**github), ORG_TYPE)]
    assert (org.default_repository_permission, org.members_can_create_private_repositories) == (
        "read",
        True,
    )
    assert org.provider == OrgProviderSettings(blog="https://acme.test")
