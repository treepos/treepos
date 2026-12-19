"""The registry's own rules: an account ID once, and each name for one account. Two accounts with
one handle are a list's repeat, which every holder's check reports (`handles_once`), so the registry
never says it again."""

from typing import Any

from tests.support.stub_kinds import kinds
from tests.support.walk import built_ok, written

from treepos.framework.handles_once import handles_once
from treepos.framework.tree import TreeContext
from treepos.kinds.account import ACCOUNT
from treepos.kinds.people import PEOPLE
from treepos.kinds.people.tree_check import tree_check

KINDS = kinds(PEOPLE, ACCOUNT)


def account(handle: str, id: int, **spec: Any) -> dict[str, Any]:
    return written("account", handle, id=id, **spec)


def problems(
    accounts: list[dict[str, Any]], retired: list[dict[str, Any]] | None = None
) -> list[tuple[str, str]]:
    people = built_ok(
        written("people", "acme-people", accounts=accounts, retired=retired or []), KINDS
    )
    return [(str(p.at), p.params["problem"]) for p in tree_check(people, TreeContext(tree=people))]


def repeated(accounts: list[dict[str, Any]], retired: list[dict[str, Any]]) -> list[str]:
    """Where every holder's check finds a handle written again."""
    people = built_ok(written("people", "acme-people", accounts=accounts, retired=retired), KINDS)
    return [str(p.at) for p in handles_once(people)]


def test_accounts_each_with_their_own_id_and_names_pass() -> None:
    assert (
        problems([account("alice", 1, aliases=["ally"]), account("bob", 2)], [account("hank", 9)])
        == []
    )


def test_an_id_twice_is_an_error_at_its_second_place() -> None:
    assert problems([account("alice", 1)], [account("hank", 1)]) == [
        ("spec.retired[0].spec.id", "account 1 is alice's already")
    ]


def test_a_handle_twice_is_a_repeat_every_holders_check_reports_once() -> None:
    twice = [account("alice", 1), account("alice", 2)]
    assert (problems(twice), repeated(twice, [])) == ([], ["spec.accounts[1].handle"])


def test_an_alias_naming_another_account_is_an_error() -> None:
    assert problems([account("alice", 1), account("bob", 2, aliases=["alice"])]) == [
        ("spec.accounts[1].spec.aliases", "alice names alice's account 1 already")
    ]


def test_a_retired_handle_given_to_someone_new_is_a_repeat_reported_once() -> None:
    live, retired = [account("hank", 3)], [account("hank", 9)]
    assert (problems(live, retired), repeated(live, retired)) == ([], ["spec.retired[0].handle"])


def test_an_alias_that_is_its_own_handle_names_its_own_account() -> None:
    assert problems([account("alice", 1, aliases=["alice"])]) == []


def test_a_retired_alias_given_to_someone_new_is_an_error() -> None:
    assert problems([account("bob", 2)], [account("hank", 9, aliases=["bob"])]) == [
        ("spec.retired[0].spec.aliases", "bob names bob's account 2 already")
    ]


def test_a_handle_another_account_holds_as_an_alias_is_an_error() -> None:
    assert problems([account("alice", 1, aliases=["al"]), account("al", 2)]) == [
        ("spec.accounts[1].handle", "al names alice's account 1 already")
    ]


def test_each_break_is_reported_in_the_order_written_even_after_a_taken_id() -> None:
    taken = [
        account("alice", 1),
        account("bob", 1, aliases=["bo"]),
        account("cy", 3, aliases=["bo"]),
    ]
    assert problems(taken) == [
        ("spec.accounts[1].spec.id", "account 1 is alice's already"),
        ("spec.accounts[2].spec.aliases", "bo names bob's account 1 already"),
    ]
