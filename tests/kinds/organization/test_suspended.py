"""Who the org keeps out: the accounts it suspends, its break-glass owners' accounts, and a warning
for each handle in a list whose account is suspended (T5)."""

from typing import Any

from tests.support.org import organization
from tests.support.people import people
from tests.support.stub_kinds import kinds
from tests.support.walk import built_ok

from treepos.core.codes import Code
from treepos.core.paths import FieldPath
from treepos.framework.built import Built
from treepos.kinds.account import ACCOUNT
from treepos.kinds.organization import ORGANIZATION
from treepos.kinds.organization.people import org_registry
from treepos.kinds.organization.suspended import break_glass_accounts, suspended, suspended_in
from treepos.kinds.people import PEOPLE
from treepos.kinds.people.registry import Registry

KINDS = kinds(ORGANIZATION, PEOPLE, ACCOUNT)

ACME = built_ok(organization(people=people()), KINDS)


def org(**spec: Any) -> Built:
    return built_ok(organization(people=people(), **spec), KINDS)


def names() -> Registry:
    registry = org_registry(ACME)
    assert registry is not None
    return registry


def member_at(index: int) -> FieldPath:
    return FieldPath(("members", index))


def warned(
    handles: list[str], accounts: frozenset[int], quiet: frozenset[int] = frozenset()
) -> list[tuple[Code, str, str]]:
    """Each problem `suspended_in` finds, as its code, its field and the handle it names."""
    found = suspended_in(names(), handles, member_at, accounts, quiet=quiet)
    return [(p.code, str(p.at), p.params["handle"]) for p in found]


def test_the_suspended_are_the_accounts_the_org_lists_named_or_not() -> None:
    assert suspended(org(suspended=[3, 77])) == {3, 77}
    assert suspended(ACME) == frozenset()


def test_the_break_glass_accounts_are_those_its_break_glass_owners_name() -> None:
    glass = org(github={"owners": ["will", "bob"]}, break_glass=["will", "bob"])
    assert break_glass_accounts(glass, names()) == {1, 3}


def test_each_handle_whose_account_is_suspended_is_warned_of_at_its_place() -> None:
    assert warned(["will", "alice", "bob"], frozenset({2, 3})) == [
        (Code.MEMBER_SUSPENDED, "members[1]", "alice"),
        (Code.MEMBER_SUSPENDED, "members[2]", "bob"),
    ]


def test_an_account_reported_elsewhere_is_left_quiet() -> None:
    found = warned(["will", "bob"], frozenset({1, 3}), quiet=frozenset({1}))
    assert found == [(Code.MEMBER_SUSPENDED, "members[1]", "bob")]
