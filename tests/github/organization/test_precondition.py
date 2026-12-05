"""The org's change's precondition: each value its plan read still holds."""

from treepos.github.organization.model import ADDRESS, Org
from treepos.github.organization.operations import UpdateOrg
from treepos.github.organization.precondition import unmet

CHANGE = UpdateOrg(
    {"default_repository_permission": "none"}, {"default_repository_permission": "read"}
)


def test_a_change_whose_reads_still_hold_can_be_written() -> None:
    assert unmet(CHANGE, {ADDRESS: Org(default_repository_permission="read")}) is None


def test_a_change_since_the_plan_or_an_org_gone_says_why() -> None:
    changed = {ADDRESS: Org(default_repository_permission="write")}
    assert (
        unmet(CHANGE, changed)
        == "the org's default_repository_permission is 'write' now, not 'read'"
    )
    assert unmet(CHANGE, {}) == "the org can't be read"
