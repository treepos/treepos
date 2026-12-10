"""The runner's own account, which a plan never removes from the org."""

from dataclasses import replace

from tests.support.repo import RUN

from treepos.framework.object_type import Spared
from treepos.github.org_member.model import OrgMember
from treepos.github.org_member.spare import spare

LIVE = {"7": OrgMember(7, "owner"), "8": OrgMember(8, "member")}


def test_the_runners_account_is_spared() -> None:
    assert spare(LIVE, set(), replace(RUN, account=7)) == Spared(frozenset({"7"}))


def test_one_not_a_member_spares_nothing() -> None:
    assert spare(LIVE, set(), replace(RUN, account=9)) == Spared()


def test_a_run_as_no_account_spares_nothing() -> None:
    assert spare(LIVE, set(), RUN) == Spared()
