"""Who a member list's members are: the accounts it names, in the order first named, but for those
retired, those it excludes and those its org suspends."""

from tests.support.org import organization
from tests.support.people import people
from tests.support.trees import member_list, team
from tests.support.walk import built_ok

from treepos.framework.tree import TreeContext
from treepos.kinds.member_source.list.members import members_of
from treepos.kinds.organization.people import org_registry


def listed(
    handles: list[str], exclude: list[str] | None = None, *, out: tuple[int, ...] = ()
) -> tuple[int, ...]:
    org = built_ok(
        organization(
            github={"members": ["will", "alice", "bob"]},
            teams=[team("devs", members=member_list(handles, exclude))],
            suspended=list(out),
            people=people(),
        )
    )
    names = org_registry(org)
    assert names is not None
    [source] = TreeContext(tree=org).of_kind("member_source/list")
    return members_of(source, org, names)


def test_a_lists_members_are_its_accounts_in_the_order_first_named() -> None:
    assert listed(["bob", "will", "ally"]) == (3, 1, 2)


def test_one_named_twice_is_a_member_once() -> None:
    assert listed(["alice", "ally", "bob"]) == (2, 3)


def test_one_it_excludes_or_the_org_suspends_isnt_a_member() -> None:
    assert listed(["will", "alice", "bob"], ["ally"], out=(3,)) == (1,)


def test_a_retired_handle_isnt_a_member() -> None:
    assert listed(["hank", "will"]) == (1,)
