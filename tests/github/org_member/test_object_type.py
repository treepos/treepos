"""The org member's object type: its address, the account ID."""

from treepos.github.org_member.key import address
from treepos.github.org_member.model import OrgMember
from treepos.github.org_member.object_type import ORG_MEMBER_TYPE


def test_the_type_addresses_a_member_by_their_account_id() -> None:
    assert ORG_MEMBER_TYPE.address(OrgMember(account=7, role="owner")) == address(7)
