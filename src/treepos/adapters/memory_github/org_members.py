"""An org's members in the in-memory GitHub, with GitHub's rules for them.

The rules are the org members contract's (tests/contracts/org_members.py): someone is invited
only if they're neither a member nor invited, an invitation stays pending until accepted, and
removing someone only invited cancels the invitation, as removing a member takes them out of
every team too. Setting the role of someone not in the org invites them in it (unverified).
What GitHub does setting the role of someone only invited isn't recorded, so the store refuses
it: apply's precondition keeps it from being sent.
"""

from collections.abc import Mapping
from dataclasses import replace
from typing import assert_never

from treepos.adapters.memory_github.store import MemoryGitHub
from treepos.github.org_member.key import address
from treepos.github.org_member.model import OrgMember
from treepos.github.org_member.operations import Invite, OrgMemberOperation, Remove, SetRole
from treepos.ports.github import ReadError, WriteRefused


class OrgMembersReader:
    def __init__(self, github: MemoryGitHub) -> None:
        self._github = github

    def read(self, org: str) -> Mapping[str, OrgMember]:
        return {address(account): member for account, member in self._github.members(org).items()}


class OrgMembersWriter:
    def __init__(self, github: MemoryGitHub) -> None:
        self._github = github

    def run(self, org: str, operation: OrgMemberOperation) -> None:
        try:
            members = self._github.members(org)
        except ReadError as error:
            raise WriteRefused(str(error)) from error
        match operation:
            case Invite(account=account, role=role):
                if account in members:
                    raise WriteRefused(f"account {account} is a member, or invited, already")
                members[account] = OrgMember(account, role, pending=True)
            case SetRole(account=account, role=role):
                if account not in members:  # GitHub invites them
                    members[account] = OrgMember(account, role, pending=True)
                elif members[account].pending:
                    raise WriteRefused(
                        f"account {account} is only invited: what setting their role does isn't"
                        " recorded"
                    )
                else:
                    members[account] = replace(members[account], role=role)
            case Remove(account=account):
                _existing(members, account)
                self._github.remove_member(org, account)
            case _:
                assert_never(operation)


def _existing(members: Mapping[int, OrgMember], account: int) -> OrgMember:
    if account not in members:
        raise WriteRefused(f"account {account} isn't a member, or invited")
    return members[account]
