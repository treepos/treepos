"""The registry's own rules: on each host, an account ID once, and each name for one account."""

from typing import Any

from tests.support.walk import built, written

from treepos.framework.tree import TreeContext
from treepos.kinds.people.tree_check import tree_check


def account(handle: str, id: int, host: str = "github.com", **spec: Any) -> dict[str, Any]:
    return written("account", handle, host=host, id=id, **spec)


def problems(
    accounts: list[dict[str, Any]], retired: list[dict[str, Any]] | None = None
) -> list[tuple[str, str]]:
    people, findings = built(
        written("people", "acme-people", accounts=accounts, retired=retired or [])
    )
    assert findings == []
    assert people is not None
    return [(str(p.at), p.params["problem"]) for p in tree_check(people, TreeContext(tree=people))]


def test_accounts_each_with_their_own_id_and_names_pass() -> None:
    assert (
        problems([account("alice", 1, aliases=["ally"]), account("bob", 2)], [account("hank", 9)])
        == []
    )


def test_the_same_person_on_two_hosts_has_an_account_on_each() -> None:
    assert problems([account("alice", 1), account("alice", 412, host="ghes.acme.internal")]) == []


def test_an_id_twice_on_a_host_is_an_error_at_its_second_place() -> None:
    assert problems([account("alice", 1)], [account("hank", 1)]) == [
        ("spec.retired[0].spec.id", "account 1 on github.com is alice's already")
    ]


def test_a_handle_twice_on_a_host_is_an_error() -> None:
    assert problems([account("alice", 1), account("alice", 2)]) == [
        ("spec.accounts[1].handle", "alice on github.com names alice's account 1 already")
    ]


def test_an_alias_naming_another_account_is_an_error() -> None:
    assert problems([account("alice", 1), account("bob", 2, aliases=["alice"])]) == [
        ("spec.accounts[1].spec.aliases", "alice on github.com names alice's account 1 already")
    ]


def test_a_retired_handle_given_to_someone_new_is_an_error() -> None:
    assert problems([account("hank", 3)], [account("hank", 9)]) == [
        ("spec.retired[0].handle", "hank on github.com names hank's account 3 already")
    ]


def test_one_id_on_two_hosts_is_two_accounts() -> None:
    assert problems([account("alice", 1), account("alice", 1, host="ghes.acme.internal")]) == []


def test_an_alias_that_is_its_own_handle_names_its_own_account() -> None:
    assert problems([account("alice", 1, aliases=["alice"])]) == []


def test_a_retired_alias_given_to_someone_new_is_an_error() -> None:
    assert problems([account("bob", 2)], [account("hank", 9, aliases=["bob"])]) == [
        ("spec.retired[0].spec.aliases", "bob on github.com names bob's account 2 already")
    ]


def test_a_handle_another_account_holds_as_an_alias_is_an_error() -> None:
    assert problems([account("alice", 1, aliases=["al"]), account("al", 2)]) == [
        ("spec.accounts[1].handle", "al on github.com names alice's account 1 already")
    ]


def test_each_break_is_reported_in_the_order_written_even_after_a_taken_id() -> None:
    assert problems([account("alice", 1), account("bob", 1), account("bob", 3)]) == [
        ("spec.accounts[1].spec.id", "account 1 on github.com is alice's already"),
        ("spec.accounts[2].handle", "bob on github.com names bob's account 1 already"),
    ]
