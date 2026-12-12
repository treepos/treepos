"""An org member's address and key: its account ID, as text."""

from treepos.github.org_member.key import address, key


def test_an_org_member_is_at_its_account_id() -> None:
    assert address(7) == "7"
    assert key(7) == ("org_member", "7")
