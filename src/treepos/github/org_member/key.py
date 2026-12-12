"""An org member's address and key: its account ID, as text, so everything naming a member names it
the same way, whatever role or invitation it has."""

from treepos.framework.object_type import Key
from treepos.github.type_names import ORG_MEMBER as TYPE_NAME


def address(account: int) -> str:
    """The address of `account`'s org membership."""
    return str(account)


def key(account: int) -> Key:
    """The key of `account`'s org membership, which plans and other types name it by."""
    return (TYPE_NAME, address(account))
