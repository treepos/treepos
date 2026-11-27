"""A team's member list, read through the org's people registry: each an account, and a member."""

from typing import Any

from tests.support.walk import built, written

from treepos.catalogue import CATALOGUE
from treepos.core.versions import SemVer
from treepos.framework.tree import TreeContext
from treepos.kinds.member_source.list.tree_check import tree_check


def account(handle: str, id: int, **spec: Any) -> dict[str, Any]:
    return written("account", handle, host="github.com", id=id, **spec)


PEOPLE = written(
    "people",
    "acme-people",
    accounts=[account("will", 1), account("alice", 2, aliases=["ally"]), account("bob", 3)],
    retired=[account("hank", 9)],
)


def problems(
    members: list[str],
    exclude: list[str] | None = None,
    *,
    org_excludes: list[str] | None = None,
    suspended: tuple[int, ...] = (),
    people: dict[str, Any] | None = PEOPLE,
) -> list[tuple[str, str, str]]:
    source = {
        "kind": "member_source/list",
        "version": "0.1.0",
        "spec": {"members": members, "exclude": exclude or []},
    }
    team = written("team", "devs", github={"name": "devs", "members": source})
    github = {
        "login": "acme",
        "owners": ["will"],
        "members": ["will", "alice"],
        "exclude_members": org_excludes or [],
    }
    fields: dict[str, Any] = {
        "github": github,
        "break_glass": ["will"],
        "teams": [team],
        "suspended": list(suspended),
    }
    if people is not None:
        fields["people"] = people
    org, findings = built(written("organization", "acme", **fields))
    assert findings == []
    assert org is not None
    ctx = TreeContext(tree=org)
    return [
        (p.code.value, str(p.at), next(iter(p.params.values())))
        for listed in ctx.of_kind("member_source/list")
        for p in tree_check(listed, ctx)
    ]


def test_members_who_are_org_members_pass() -> None:
    assert problems(["will", "ally"]) == []


def test_a_member_naming_no_account_is_an_error() -> None:
    assert problems(["will", "zed"]) == [
        ("people_binding_invalid", "spec.members[1]", "zed names no account on github.com")
    ]


def test_a_retired_member_is_dropped_with_a_warning() -> None:
    assert problems(["will", "hank"]) == [("retired_handle_used", "spec.members[1]", "hank")]


def test_a_member_the_org_doesnt_include_is_an_error() -> None:
    assert problems(["will", "bob"]) == [("not_a_member", "spec.members[1]", "bob")]


def test_a_member_its_exclusion_names_is_dropped_with_a_warning_and_needs_no_membership() -> None:
    assert problems(["will", "bob"], exclude=["bob"]) == [
        ("member_excluded", "spec.members[1]", "bob")
    ]


def test_an_exclusion_naming_a_member_by_an_alias_drops_them() -> None:
    assert problems(["will", "alice"], exclude=["ally"]) == [
        ("member_excluded", "spec.members[1]", "alice")
    ]


def test_an_exclusion_matching_no_member_is_a_warning() -> None:
    assert problems(["will"], exclude=["ally"]) == [("exclusion_unused", "spec.exclude[0]", "ally")]


def test_an_exclusion_naming_no_one_is_reported_once_as_such() -> None:
    assert problems(["will"], exclude=["zed", "hank"]) == [
        ("people_binding_invalid", "spec.exclude[0]", "zed names no account on github.com"),
        ("retired_handle_used", "spec.exclude[1]", "hank"),
    ]


def test_a_member_the_org_itself_excludes_isnt_a_member() -> None:
    assert problems(["will", "alice"], org_excludes=["alice"]) == [
        ("not_a_member", "spec.members[1]", "alice")
    ]


def test_an_org_with_no_registry_built_says_nothing_about_its_teams_lists() -> None:
    assert problems(["will", "zed"], people=None) == []


def test_the_member_list_kind_runs_this_check() -> None:
    assert (
        CATALOGUE.definition("member_source/list", SemVer.parse("0.1.0")).kind.tree_check
        is tree_check
    )


def test_a_suspended_member_is_dropped_with_a_warning_and_is_no_member_to_miss() -> None:
    assert problems(["will", "ally"], suspended=(2,)) == [
        ("member_suspended", "spec.members[1]", "ally")
    ]


def test_a_member_excluded_and_suspended_is_warned_on_for_each() -> None:
    assert problems(["will", "alice"], ["ally"], suspended=(2,)) == [
        ("member_excluded", "spec.members[1]", "alice"),
        ("member_suspended", "spec.members[1]", "alice"),
    ]


def test_a_break_glass_owner_suspended_is_told_so_on_the_org_not_here() -> None:
    assert problems(["will", "alice"], suspended=(1,)) == []
