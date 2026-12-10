"""An org member's address and key: its account ID, as text."""

from treepos.github.org_member.key import address, key
from treepos.github.org_member.model import OrgMember
from treepos.github.org_member.object_type import ORG_MEMBER_TYPE


def test_an_org_member_is_at_its_account_id() -> None:
    assert address(7) == "7"
    assert key(7) == ("org_member", "7")


def test_the_type_addresses_a_member_by_it() -> None:
    assert ORG_MEMBER_TYPE.address(OrgMember(account=7, role="owner")) == address(7)
