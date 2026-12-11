"""The org's object type: its one address."""

from treepos.github.organization.model import ADDRESS, Org
from treepos.github.organization.object_type import ORG_TYPE


def test_an_org_is_at_its_one_address_whatever_its_plan() -> None:
    assert (ORG_TYPE.address(Org()), ORG_TYPE.address(Org(plan="team"))) == (ADDRESS, ADDRESS)
