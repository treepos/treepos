"""The registry as config reads it: on one host, each name an account, retired or unknown."""

from typing import Any

from tests.support.walk import built, written

from treepos.kinds.people.registry import named_by, registry, whole


def account(handle: str, id: int, host: str = "github.com", **spec: Any) -> dict[str, Any]:
    return written("account", handle, host=host, id=id, **spec)


PEOPLE, _ = built(
    written(
        "people",
        "acme-people",
        accounts=[
            account("alice", 1, aliases=["ally"]),
            account("bob", 2, host="ghes.acme.internal"),
        ],
        retired=[account("hank", 9, aliases=["henry"])],
    )
)


def test_a_handle_or_an_alias_names_its_accounts_id_on_the_host() -> None:
    assert PEOPLE is not None
    names = registry(PEOPLE, "github.com")
    assert (names.account("alice"), names.account("ally")) == (1, 1)


def test_an_account_on_another_host_names_nothing_here() -> None:
    assert PEOPLE is not None
    assert registry(PEOPLE, "github.com").account("bob") is None
    assert registry(PEOPLE, "ghes.acme.internal").account("bob") == 2


def test_a_retired_handle_or_alias_names_no_account_and_is_known_as_retired() -> None:
    assert PEOPLE is not None
    names = registry(PEOPLE, "github.com")
    assert [names.account(h) for h in ("hank", "henry")] == [None, None]
    assert [names.retired(h) for h in ("hank", "henry", "alice", "nobody")] == [
        True,
        True,
        False,
        False,
    ]


def test_a_registry_is_whole_when_every_account_it_lists_was_built() -> None:
    assert PEOPLE is not None
    assert whole(PEOPLE)
    broken, _ = built(written("people", "acme-people", accounts=[account("alice", 1), {"x": 1}]))
    assert broken is not None
    assert not whole(broken)


def test_names_are_the_accounts_they_name_on_the_host_retired_or_not() -> None:
    assert PEOPLE is not None
    names = frozenset({"ally", "henry", "bob", "nobody"})
    assert named_by(PEOPLE, names, "github.com") == (
        frozenset({1, 9}),
        frozenset({"ally", "henry"}),
    )
    assert named_by(PEOPLE, names, "ghes.acme.internal") == (frozenset({2}), frozenset({"bob"}))


def test_a_name_given_to_two_accounts_names_both() -> None:
    accounts = [account("will", 1), account("x", 5, aliases=["will"])]
    twice, _ = built(written("people", "acme-people", accounts=accounts))
    assert twice is not None
    named = named_by(twice, frozenset({"will"}), "github.com")
    assert named == (frozenset({1, 5}), frozenset({"will"}))
