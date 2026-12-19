"""Who an org keeps out whatever else is wrong: the suspended, but for its break-glass owners."""

from typing import Any

from tests.support.org import organization
from tests.support.people import account, people
from tests.support.stub_kinds import kinds
from tests.support.walk import built

from treepos.kinds.account import ACCOUNT
from treepos.kinds.organization import ORGANIZATION
from treepos.kinds.organization.barred import barred
from treepos.kinds.people import PEOPLE

KINDS = kinds(ORGANIZATION, PEOPLE, ACCOUNT)

NOT_AN_ACCOUNT = account("carol", 4, aliases=["Ally"])


def barred_by(**spec: Any) -> frozenset[int]:
    """Who `acme` bars, its break-glass owners its owners and members too unless `github` says."""
    glass = spec.get("break_glass", ["will"])
    given: dict[str, Any] = {"github": {"owners": glass, "members": glass}}
    org, _ = built(organization(**(given | spec)), KINDS)
    assert org is not None
    return barred(org)


def test_each_account_suspended_is_barred_whether_or_not_any_list_names_it() -> None:
    org = {"github": {"members": ["will", "bob"]}, "people": people(), "suspended": [3, 77]}
    assert barred_by(**org) == {3, 77}


def test_a_break_glass_owner_never_is_though_suspended() -> None:
    assert barred_by(people=people(), break_glass=["will"], suspended=[1, 3]) == {3}


def test_a_registry_with_a_mistake_in_another_account_still_says_who_is_break_glass() -> None:
    registry = people([account("will", 1), NOT_AN_ACCOUNT])
    assert barred_by(people=registry, break_glass=["will"], suspended=[1, 3]) == {3}


def test_nobody_is_while_a_break_glass_owners_account_isnt_known() -> None:
    assert barred_by(people=people(), break_glass=["will", "nobody"], suspended=[3]) == frozenset()
    registry = people([NOT_AN_ACCOUNT])
    assert barred_by(people=registry, break_glass=["will"], suspended=[3]) == frozenset()
    assert barred_by(people=None, break_glass=["will"], suspended=[3]) == frozenset()


def test_every_account_a_break_glass_handle_could_mean_is_kept() -> None:
    twice = people([account("will", 1), account("other", 5, aliases=["will"]), account("bob", 3)])
    assert barred_by(people=twice, suspended=[1, 3, 5]) == {3}
    retired = {"break_glass": ["will", "hank"], "suspended": [3, 9]}
    assert barred_by(people=people(), **retired) == {3}
    by_alias = {"break_glass": ["ally"], "suspended": [2, 3]}
    assert barred_by(people=people(), **by_alias) == {3}
