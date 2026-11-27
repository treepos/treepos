"""An org member's diff: someone not in the org is invited, in their role; a member in another
role has it set; someone already invited is left to accept, since the invitation stands."""

from treepos.github.org_member.model import OrgMember
from treepos.github.org_member.operations import Invite, OrgMemberOperation, SetRole


def diff(desired: OrgMember, live: OrgMember | None) -> tuple[OrgMemberOperation, ...]:
    if live is None:
        return (Invite(desired.account, desired.role),)
    if live.pending or live.role == desired.role:
        return ()
    return (SetRole(desired.account, desired.role, expect=seen(live)),)


def seen(live: OrgMember) -> dict[str, object]:
    """What a change to `live` expects still holds: its role, and whether it's pending."""
    return {"role": live.role, "pending": live.pending}
