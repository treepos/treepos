"""What every reader and writer of an org's members keeps: GitHub's rules for them.

Its people are attributes, so a run with few real accounts names its own: `alice`, a member, and
`carol`, someone a test invites, may be one account, and `owner` is an org owner. A test marked
`unverified` states a rule research doesn't record from GitHub's docs, to confirm against a sandbox
org; the rest are rules research records.
"""

from collections.abc import Iterable

import pytest

from tests.contracts.settling import Settles
from treepos.github.org_member.model import OrgMember
from treepos.github.org_member.operations import Invite, OrgMemberOperation, Remove, SetRole
from treepos.ports.github import Reader, ReadError, Writer, WriteRefused

ORG = "acme"


class OrgMembersContract(Settles):
    org = ORG  # the org it's run in: a sandbox's run sets its own
    alice, owner, carol = 7, 8, 9  # account IDs: a sandbox's run sets its own

    def make(
        self, members: Iterable[OrgMember]
    ) -> tuple[Reader[OrgMember], Writer[OrgMemberOperation]]:
        """A reader and a writer over org `self.org`, holding exactly these members."""
        raise NotImplementedError

    def members(self, *members: OrgMember) -> tuple[Reader[OrgMember], Writer[OrgMemberOperation]]:
        return self.make(members)

    def reads(self, reader: Reader[OrgMember], *members: OrgMember) -> None:
        """The org reads as holding exactly these members, once GitHub shows them."""
        wanted = {str(m.account): m for m in members}
        self.settled(lambda: _equal(reader.read(self.org), wanted))

    def test_an_orgs_members_are_read_by_account_with_their_role(self) -> None:
        alice, owner = OrgMember(self.alice, "member"), OrgMember(self.owner, "owner")
        reader, _ = self.members(alice, owner)
        self.reads(reader, alice, owner)

    def test_an_org_that_cant_be_read_is_a_read_error_never_an_org_with_no_members(self) -> None:
        reader, _ = self.members()
        with pytest.raises(ReadError):
            reader.read("no-such-org")

    def test_someone_invited_is_read_as_pending_in_the_role_they_were_invited_to(self) -> None:
        reader, writer = self.members()
        writer.run(self.org, Invite(self.carol, "owner"))
        self.reads(reader, OrgMember(self.carol, "owner", pending=True))

    def test_a_member_isnt_invited_again(self) -> None:
        _, writer = self.members(OrgMember(self.alice, "member"))
        with pytest.raises(WriteRefused):
            writer.run(self.org, Invite(self.alice, "member"))

    @pytest.mark.unverified
    def test_inviting_someone_invited_already_leaves_their_invitation_as_it_was(self) -> None:
        reader, writer = self.members(OrgMember(self.carol, "member", pending=True))
        writer.run(self.org, Invite(self.carol, "owner"))
        self.reads(reader, OrgMember(self.carol, "member", pending=True))

    def test_a_members_role_is_set(self) -> None:
        reader, writer = self.members(OrgMember(self.alice, "member"))
        writer.run(self.org, SetRole(self.alice, "owner", expect={}))
        self.reads(reader, OrgMember(self.alice, "owner"))

    def test_an_owner_is_made_a_member(self) -> None:
        reader, writer = self.members(OrgMember(self.alice, "owner"))
        writer.run(self.org, SetRole(self.alice, "member", expect={}))
        self.reads(reader, OrgMember(self.alice, "member"))

    def test_a_member_is_removed(self) -> None:
        reader, writer = self.members(OrgMember(self.alice, "member"))
        writer.run(self.org, Remove(self.alice, expect={}))
        self.reads(reader)

    def test_an_invitation_is_cancelled(self) -> None:
        reader, writer = self.members(OrgMember(self.carol, "member", pending=True))
        writer.run(self.org, Remove(self.carol, expect={}))
        self.reads(reader)

    @pytest.mark.unverified
    def test_setting_the_role_of_someone_not_in_the_org_invites_them_in_it(self) -> None:
        reader, writer = self.members()
        writer.run(self.org, SetRole(self.carol, "owner", expect={}))
        self.reads(reader, OrgMember(self.carol, "owner", pending=True))

    @pytest.mark.unverified
    def test_setting_the_role_of_someone_only_invited_leaves_them_invited_in_it(self) -> None:
        reader, writer = self.members(OrgMember(self.carol, "member", pending=True))
        writer.run(self.org, SetRole(self.carol, "owner", expect={}))
        self.reads(reader, OrgMember(self.carol, "owner", pending=True))

    def test_removing_someone_not_in_the_org_is_refused(self) -> None:
        _, writer = self.members()
        with pytest.raises(WriteRefused):
            writer.run(self.org, Remove(self.alice, expect={}))

    def test_a_write_to_an_org_that_cant_be_read_is_refused(self) -> None:
        _, writer = self.members()
        with pytest.raises(WriteRefused):
            writer.run("no-such-org", Invite(self.alice, "member"))


def _equal(read: object, wanted: object) -> None:
    assert read == wanted
