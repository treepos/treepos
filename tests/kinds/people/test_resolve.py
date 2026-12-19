"""Handles in config read through the registry: retired ones dropped, unknown ones errors, and
the accounts a list keeps once its exclusions are taken out."""

from tests.support.stub_kinds import kinds
from tests.support.walk import built, written

from treepos.core.paths import FieldPath
from treepos.kinds.account import ACCOUNT
from treepos.kinds.people import PEOPLE
from treepos.kinds.people.registry import Registry, registry
from treepos.kinds.people.resolve import accounts, excluded, in_order, kept, unresolved

KINDS = kinds(PEOPLE, ACCOUNT)

ACME_PEOPLE, _ = built(
    written(
        "people",
        "acme-people",
        accounts=[
            written("account", "alice", id=1, aliases=["ally"]),
            written("account", "bob", id=2),
            written("account", "cy", id=3),
        ],
        retired=[written("account", "hank", id=9)],
    ),
    KINDS,
)


def member_at(index: int) -> FieldPath:
    return FieldPath(("members", index))


def names() -> Registry:
    assert ACME_PEOPLE is not None
    return registry(ACME_PEOPLE)


def found(handles: list[str], quiet: frozenset[str] = frozenset()) -> list[tuple[str, str]]:
    return [(p.code.value, str(p.at)) for p in unresolved(names(), handles, member_at, quiet=quiet)]


def test_a_handle_naming_an_account_is_resolved() -> None:
    assert found(["alice"]) == []


def test_a_retired_handle_is_a_warning_and_an_unknown_one_an_error_each_where_written() -> None:
    assert found(["alice", "hank", "zed"]) == [
        ("retired_handle_used", "members[1]"),
        ("people_binding_invalid", "members[2]"),
    ]


def test_a_quiet_retired_handle_is_left_to_whatever_reports_it() -> None:
    assert found(["hank"], quiet=frozenset({"hank"})) == []


def test_handles_name_the_accounts_a_handle_and_its_alias_share_not_the_retired_or_unknown() -> (
    None
):
    assert accounts(names(), ["alice", "ally", "bob", "hank", "zed"]) == frozenset({1, 2})


def test_an_exclusion_names_the_accounts_of_its_handles_by_any_alias_too() -> None:
    assert excluded(names(), ["ally", "hank", "zed"]) == frozenset({1})


def test_a_list_keeps_the_accounts_its_members_name_that_no_exclusion_does() -> None:
    assert kept(names(), ["alice", "bob", "cy", "hank"], ["bob"]) == frozenset({1, 3})


def test_an_exclusion_by_an_alias_takes_out_the_person_a_member_names_by_another_handle() -> None:
    assert kept(names(), ["alice", "bob"], ["ally"]) == frozenset({2})


def test_an_exclusion_naming_no_member_takes_out_nothing() -> None:
    assert kept(names(), ["alice"], ["bob", "zed"]) == frozenset({1})


def test_the_accounts_kept_are_each_listed_once_in_the_order_first_named() -> None:
    handles = ["cy", "alice", "hank", "bob", "ally", "cy", "zed"]
    assert in_order(names(), handles, frozenset({1, 3})) == (3, 1)
