"""What an org wants of GitHub: its members, by account, each an owner or a plain member."""

from typing import Any

from tests.support.org import organization
from tests.support.people import account, people
from tests.support.repo import RUN
from tests.support.stub_kinds import kinds
from tests.support.walk import built, built_ok, written

from treepos.core.paths import NodePath
from treepos.framework.object_type import ObjectType
from treepos.framework.tree import Barred, DesiredContext, OnlyHere, Wanted
from treepos.github.mark_properties.definitions import DEFINITIONS
from treepos.github.mark_properties.model import MarkProperties
from treepos.github.mark_properties.object_type import MARK_PROPERTIES_TYPE
from treepos.github.org_member.key import key
from treepos.github.org_member.model import OrgMember
from treepos.github.org_member.object_type import ORG_MEMBER_TYPE
from treepos.github.organization.object_type import ORG_TYPE
from treepos.github.organization.provider import OrgProviderSettings
from treepos.kinds.account import ACCOUNT
from treepos.kinds.organization import ORGANIZATION
from treepos.kinds.organization.desired import desired
from treepos.kinds.people import PEOPLE

KINDS = kinds(ORGANIZATION, PEOPLE, ACCOUNT)


def said(org: dict[str, Any]) -> list[Wanted[Any] | Barred | OnlyHere]:
    tree = built_ok(org, KINDS)
    return list(desired(tree, DesiredContext(tree=tree, run=RUN)))


def wanted_of(org: dict[str, Any], type_: ObjectType[Any, Any]) -> list[Wanted[Any]]:
    return [w for w in said(org) if isinstance(w, Wanted) and w.type is type_]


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


def test_an_owner_is_wanted_as_one_without_being_listed_as_a_member() -> None:
    assert accounts(owners=["will", "alice"], members=["bob"]) == [
        (1, "owner"),
        (2, "owner"),
        (3, "member"),
    ]


def test_an_owner_listed_as_a_member_too_by_any_name_is_wanted_once_as_an_owner() -> None:
    both = accounts(owners=["will", "alice"], members=["ally", "will"])
    assert both == [(1, "owner"), (2, "owner")]


def test_an_owner_suspended_or_retired_isnt_wanted() -> None:
    owners = {"owners": ["will", "alice", "hank"], "members": []}
    org = organization(github=owners, people=people(), suspended=[2])
    assert [(w.model.account, w.model.role) for w in wanted_of(org, ORG_MEMBER_TYPE)] == [
        (1, "owner")
    ]


def test_an_exclusion_takes_out_members_but_never_an_owner() -> None:
    excluding = {"members": ["alice", "bob"], "exclude_members": ["ally", "bob"]}
    assert accounts(owners=["will", "alice"], **excluding) == [(1, "owner"), (2, "owner")]


def test_its_members_are_those_its_list_keeps_of_what_it_names_and_excludes() -> None:
    github = {"members": ["bob", "will", "alice", "ally"], "exclude_members": ["alice"]}
    org = organization(github=github, people=people(), suspended=[3])
    assert [w.model.account for w in wanted_of(org, ORG_MEMBER_TYPE)] == [1]


def test_only_the_orgs_node_wants_its_members() -> None:
    assert OnlyHere(ORG_MEMBER_TYPE) in said(organization(people=people()))


def test_who_it_bars_is_barred_as_an_org_member() -> None:
    org = organization(github={"members": ["will"]}, people=people(), suspended=[3])
    assert [s for s in said(org) if isinstance(s, Barred)] == [Barred(key(3))]


def test_who_it_bars_is_barred_though_its_registry_isnt_built_whole() -> None:
    wrong = people([account("will", 1), account("alice", 2, aliases=["Ally"])])
    tree, _ = built(organization(github={"members": ["will"]}, people=wrong, suspended=[3]), KINDS)
    assert tree is not None
    told = list(desired(tree, DesiredContext(tree=tree, run=RUN)))
    members = [w for w in told if isinstance(w, Wanted) and w.type is ORG_MEMBER_TYPE]
    assert (Barred(key(3)) in told, members) == (True, [])


def test_with_no_registry_nothing_is_wanted_as_its_errors_hold_the_org() -> None:
    assert members(registry=False) == []


def org_written(**github: Any) -> dict[str, Any]:
    """An org written out, as the tests of what it wants of GitHub are about its settings."""
    settings = {"login": "acme", "owners": ["will"]} | github
    return written("organization", "acme", github=settings, break_glass=["will"])


def test_the_org_wants_treeposs_mark_properties_in_its_node() -> None:
    assert wanted_of(org_written(), MARK_PROPERTIES_TYPE) == [
        Wanted(MARK_PROPERTIES_TYPE, MarkProperties(DEFINITIONS), NodePath(("acme",)))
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
