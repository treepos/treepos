"""Who a member list keeps (`list_members`): the accounts it names, each once, in the order first
named, but for those retired, those it excludes and those its org suspends (T5)."""

from tests.support.org import organization
from tests.support.people import people
from tests.support.stub_kinds import kinds
from tests.support.walk import built_ok

from treepos.kinds.account import ACCOUNT
from treepos.kinds.organization import ORGANIZATION
from treepos.kinds.organization.people import list_members, org_registry
from treepos.kinds.people import PEOPLE

KINDS = kinds(ORGANIZATION, PEOPLE, ACCOUNT)


def members(
    handles: list[str], exclude: list[str] | None = None, *, out: tuple[int, ...] = ()
) -> tuple[int, ...]:
    org = built_ok(
        organization(github={"members": ["will"]}, suspended=list(out), people=people()), KINDS
    )
    names = org_registry(org)
    assert names is not None
    return list_members(org, names, handles, exclude or [])


def test_a_list_keeps_its_accounts_in_the_order_first_named() -> None:
    assert members(["bob", "will", "ally"]) == (3, 1, 2)


def test_one_named_twice_is_kept_once() -> None:
    assert members(["alice", "ally", "bob"]) == (2, 3)


def test_one_it_excludes_isnt_kept() -> None:
    assert members(["will", "alice", "bob"], ["ally"]) == (1, 3)


def test_one_the_org_suspends_isnt_kept() -> None:
    assert members(["will", "alice", "bob"], out=(3,)) == (1, 2)


def test_a_retired_handle_isnt_kept() -> None:
    assert members(["hank", "will"]) == (1,)
