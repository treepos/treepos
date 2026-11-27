"""An organization's rules on the people it names: each handle an account, and owners members."""

from typing import Any

from tests.support.walk import built, written

from treepos.framework.tree import TreeContext
from treepos.kinds.organization.tree_check import tree_check


def account(handle: str, id: int) -> dict[str, Any]:
    return written("account", handle, host="github.com", id=id)


PEOPLE = written(
    "people",
    "acme-people",
    accounts=[
        account("will", 1),
        written("account", "alice", host="github.com", id=2, aliases=["ally"]),
        account("bob", 3),
    ],
    retired=[account("hank", 9)],
)


def problems(
    *,
    people: dict[str, Any] | None = PEOPLE,
    break_glass: tuple[str, ...] = ("will",),
    suspended: tuple[int, ...] = (),
    **github: Any,
) -> list[tuple[str, str, str]]:
    github = {"login": "acme", "owners": ["will"], "members": ["will"]} | github
    fields: dict[str, Any] = {
        "github": github,
        "break_glass": list(break_glass),
        "suspended": list(suspended),
    }
    if people is not None:
        fields["people"] = people
    org, findings = built(written("organization", "acme", **fields))
    assert findings == []
    assert org is not None
    return [
        (p.code.value, str(p.at), next(iter(p.params.values()), ""))
        for p in tree_check(org, TreeContext(tree=org))
    ]


def test_handles_naming_accounts_and_owners_who_are_members_pass() -> None:
    assert problems(members=["will", "alice", "bob"], exclude_members=["bob"]) == []


def test_an_org_naming_handles_reads_a_people_registry() -> None:
    assert problems(people=None) == [
        (
            "people_binding_invalid",
            "spec.people",
            "the org names people by handle, so it reads a people registry",
        )
    ]


def test_a_handle_naming_no_account_is_an_error_at_each_use() -> None:
    assert problems(members=["will", "carol"], exclude_members=["dan"]) == [
        (
            "people_binding_invalid",
            "spec.github.members[1]",
            "carol names no account on github.com",
        ),
        (
            "people_binding_invalid",
            "spec.github.exclude_members[0]",
            "dan names no account on github.com",
        ),
    ]


def test_a_retired_handle_in_a_list_is_dropped_with_a_warning() -> None:
    assert problems(members=["will", "hank"]) == [
        ("retired_handle_used", "spec.github.members[1]", "hank")
    ]


def test_a_retired_handle_is_never_break_glass() -> None:
    found = problems(owners=["will", "hank"], members=["will"], break_glass=("will", "hank"))
    assert found == [
        (
            "people_binding_invalid",
            "spec.break_glass[1]",
            "hank is retired, so can't be break-glass",
        )
    ]


def test_an_owner_the_orgs_members_dont_include_is_an_error() -> None:
    assert problems(owners=["will", "alice"], members=["will"]) == [
        ("not_a_member", "spec.github.owners[1]", "alice")
    ]


def test_an_owner_the_org_excludes_isnt_a_member() -> None:
    assert problems(
        owners=["will", "alice"], members=["will", "alice"], exclude_members=["alice"]
    ) == [("not_a_member", "spec.github.owners[1]", "alice")]


def test_an_owner_who_is_a_member_by_an_alias_is_a_member() -> None:
    assert problems(owners=["will", "alice"], members=["will", "ally"]) == []


def test_an_owner_excluded_by_an_alias_isnt_a_member() -> None:
    assert problems(
        owners=["will", "alice"], members=["will", "alice"], exclude_members=["ally"]
    ) == [("not_a_member", "spec.github.owners[1]", "alice")]


def test_a_retired_owner_is_warned_on_once_and_is_no_member_to_miss() -> None:
    assert problems(owners=["will", "hank"]) == [
        ("retired_handle_used", "spec.github.owners[1]", "hank")
    ]


def test_a_retired_handle_excluded_is_dropped_with_a_warning_too() -> None:
    assert problems(exclude_members=["hank"]) == [
        ("retired_handle_used", "spec.github.exclude_members[0]", "hank")
    ]


def test_an_unknown_break_glass_owner_is_an_error_where_each_names_them() -> None:
    assert problems(owners=["will", "zed"], break_glass=("will", "zed")) == [
        ("people_binding_invalid", "spec.github.owners[1]", "zed names no account on github.com"),
        ("people_binding_invalid", "spec.break_glass[1]", "zed names no account on github.com"),
    ]


def test_a_registry_that_couldnt_be_built_holds_the_org_and_says_nothing_more() -> None:
    broken = written("people", "acme-people", accounts=[written("account", "will", id=1)])
    github = {"login": "acme", "owners": ["will"], "members": ["will"]}
    org, findings = built(
        written("organization", "acme", github=github, break_glass=["will"], people=broken)
    )
    assert findings != []
    assert org is not None
    assert list(tree_check(org, TreeContext(tree=org))) == []


def test_a_suspended_member_is_dropped_with_a_warning_at_each_list() -> None:
    assert problems(owners=["will", "ally"], members=["will", "alice"], suspended=(2,)) == [
        ("member_suspended", "spec.github.owners[1]", "ally"),
        ("member_suspended", "spec.github.members[1]", "alice"),
    ]


def test_a_suspended_break_glass_owner_is_an_error_and_only_that() -> None:
    found = problems(owners=["will"], members=["will"], suspended=(1,))
    assert found == [("break_glass_suspended", "spec.break_glass[0]", "will")]


def test_a_break_glass_owner_suspended_is_found_by_account_whatever_handle_names_them() -> None:
    found = problems(owners=["alice"], members=["ally"], break_glass=("alice",), suspended=(2,))
    assert found == [("break_glass_suspended", "spec.break_glass[0]", "alice")]
