"""The org's diff and removal: nothing planned for it, at its one address, and never removed."""

from treepos.github.organization.diff import diff, remove
from treepos.github.organization.model import ADDRESS, Org
from treepos.github.organization.object_type import ORG_TYPE


def test_an_org_is_at_its_one_address_whatever_its_plan() -> None:
    assert (ORG_TYPE.address(Org()), ORG_TYPE.address(Org(plan="team"))) == (ADDRESS, ADDRESS)


def test_nothing_is_planned_for_an_org_and_it_is_never_removed() -> None:
    assert (diff(Org(), Org(plan="free")), diff(Org(), None), remove([Org(plan="free")])) == (
        (),
        (),
        (),
    )
