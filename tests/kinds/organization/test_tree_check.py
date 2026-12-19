"""An organization's rules on the people it names: each handle an account, break-glass kept."""

from typing import Any

from tests.support.org import organization
from tests.support.people import people
from tests.support.stub_kinds import kinds
from tests.support.walk import built, built_codes, built_ok, written

from treepos.core.codes import Code
from treepos.framework.tree import TreeContext
from treepos.kinds.account import ACCOUNT
from treepos.kinds.organization import ORGANIZATION
from treepos.kinds.organization.tree_check import tree_check
from treepos.kinds.people import PEOPLE

KINDS = kinds(ORGANIZATION, PEOPLE, ACCOUNT)


def problems(
    *,
    registry: bool = True,
    break_glass: tuple[str, ...] = ("will",),
    suspended: tuple[int, ...] = (),
    **github: Any,
) -> list[tuple[str, str, str]]:
    with_people: dict[str, Any] = {"people": people()} if registry else {}
    org = built_ok(
        organization(
            github={"members": ["will"]} | github,
            break_glass=list(break_glass),
            suspended=list(suspended),
            **with_people,
        ),
        KINDS,
    )
    return [
        (p.code.value, str(p.at), next(iter(p.params.values()), ""))
        for p in tree_check(org, TreeContext(tree=org))
    ]


def test_handles_naming_accounts_pass() -> None:
    assert problems(members=["will", "alice", "bob"], exclude_members=["bob"]) == []


def test_a_base_permission_reaching_the_runner_repo_is_warned_of_with_the_rest() -> None:
    assert problems(base_permission="write") == [
        ("base_permission_grants_runner_repo_write", "spec.github.base_permission", "write")
    ]


def test_an_org_naming_handles_reads_a_people_registry() -> None:
    assert problems(registry=False) == [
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
            "carol names no account in the registry",
        ),
        (
            "people_binding_invalid",
            "spec.github.exclude_members[0]",
            "dan names no account in the registry",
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


def test_an_owner_needs_no_place_among_the_members() -> None:
    assert problems(owners=["will", "alice"], members=[]) == []


def test_an_owner_the_org_also_excludes_is_no_problem() -> None:
    assert problems(owners=["will", "alice"], exclude_members=["will", "ally"]) == []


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
        ("people_binding_invalid", "spec.github.owners[1]", "zed names no account in the registry"),
        ("people_binding_invalid", "spec.break_glass[1]", "zed names no account in the registry"),
    ]


def test_a_registry_that_couldnt_be_built_holds_the_org_and_says_nothing_more() -> None:
    broken = written("people", "acme-people", accounts=[written("account", "will", id=0)])
    document = organization(github={"members": ["will"]}, people=broken)
    org, _ = built(document, KINDS)
    assert built_codes(document, KINDS) == [
        ("spec.people.spec.accounts[0].spec.id", Code.SCHEMA_INVALID)
    ]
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
