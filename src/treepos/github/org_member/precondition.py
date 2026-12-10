"""An org member operation's precondition, re-checked against the org's members before writing.

An invitation needs them neither a member nor invited; a change needs them as its plan saw them.
"""

from collections.abc import Mapping

from treepos.github.org_member.key import address
from treepos.github.org_member.model import OrgMember
from treepos.github.org_member.operations import Invite, OrgMemberOperation, Remove, SetRole


def unmet(operation: OrgMemberOperation, live: Mapping[str, OrgMember]) -> str | None:
    """Why `operation` can't be written now, or none if it can; `live` is by account ID."""
    member = live.get(address(operation.account))
    match operation:
        case Invite(account=account):
            return None if member is None else f"account {account} is a member, or invited, already"
        case SetRole(account=account, expect=expect) | Remove(account=account, expect=expect):
            if member is None:
                return f"account {account} isn't a member, or invited, now"
            for name, expected in expect.items():
                if (now := getattr(member, name)) != expected:
                    return f"account {account}'s {name} is {now} now, not {expected}"
            return None
