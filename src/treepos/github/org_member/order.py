"""How an org member's operations sit in a plan: an invitation provides the member, so what needs
them in the org can wait for it; each member nobody declares is removed on their own."""

from collections.abc import Sequence

from treepos.framework.object_type import Key
from treepos.framework.run import Run
from treepos.github.org_member.diff import seen
from treepos.github.org_member.key import key
from treepos.github.org_member.model import OrgMember
from treepos.github.org_member.operations import Invite, OrgMemberOperation, Remove


def provides(operation: OrgMemberOperation) -> tuple[Key, ...]:
    return (key(operation.account),) if isinstance(operation, Invite) else ()


def remove(live: Sequence[OrgMember], run: Run) -> tuple[Remove, ...]:
    """Remove each member nobody declares, or cancel their invitation, expecting them as seen."""
    return tuple(Remove(member.account, expect=seen(member)) for member in live)
