"""What every reader and writer of an org's members keeps: GitHub's rules for them.

A writer is sent only what apply's precondition finds still holds, so what GitHub does setting the
role of someone only invited isn't stated: the precondition keeps it from being sent. A test marked
`unverified` states a rule research doesn't record from GitHub's docs, to confirm against a sandbox
org; the rest are rules research records.
"""

from collections.abc import Iterable

import pytest

from treepos.github.org_member.model import OrgMember
from treepos.github.org_member.operations import Invite, OrgMemberOperation, Remove, SetRole
from treepos.ports.github import Reader, ReadError, Writer, WriteRefused

ORG = "acme"
ALICE = OrgMember(account=7, role="member")


class OrgMembersContract:
    org = ORG  # the org it's run in: a sandbox's run sets its own

    def make(
        self, members: Iterable[OrgMember]
    ) -> tuple[Reader[OrgMember], Writer[OrgMemberOperation]]:
        """A reader and a writer over org `self.org`, holding exactly these members."""
        raise NotImplementedError

    def members(self, *members: OrgMember) -> tuple[Reader[OrgMember], Writer[OrgMemberOperation]]:
        return self.make(members)

    def test_an_orgs_members_are_read_by_account_with_their_role(self) -> None:
        reader, _ = self.members(ALICE, OrgMember(account=8, role="owner"))
        assert reader.read(self.org) == {"7": ALICE, "8": OrgMember(account=8, role="owner")}

    def test_an_org_that_cant_be_read_is_a_read_error_never_an_org_with_no_members(self) -> None:
        reader, _ = self.members()
        with pytest.raises(ReadError):
            reader.read("no-such-org")

    def test_someone_invited_is_read_as_pending_in_the_role_they_were_invited_to(self) -> None:
        reader, writer = self.members()
        writer.run(self.org, Invite(9, "owner"))
        assert reader.read(self.org) == {"9": OrgMember(account=9, role="owner", pending=True)}

    @pytest.mark.parametrize("account", [7, 9], ids=["a member", "invited"])
    def test_someone_in_the_org_or_invited_already_isnt_invited_again(self, account: int) -> None:
        _, writer = self.members(ALICE, OrgMember(account=9, role="member", pending=True))
        with pytest.raises(WriteRefused):
            writer.run(self.org, Invite(account, "member"))

    def test_a_members_role_is_set(self) -> None:
        reader, writer = self.members(ALICE)
        writer.run(self.org, SetRole(7, "owner", expect={}))
        assert reader.read(self.org)["7"].role == "owner"

    def test_a_member_is_removed(self) -> None:
        reader, writer = self.members(ALICE)
        writer.run(self.org, Remove(7, expect={}))
        assert reader.read(self.org) == {}

    def test_an_invitation_is_cancelled(self) -> None:
        reader, writer = self.members(OrgMember(account=9, role="member", pending=True))
        writer.run(self.org, Remove(9, expect={}))
        assert reader.read(self.org) == {}

    @pytest.mark.unverified
    def test_setting_the_role_of_someone_not_in_the_org_invites_them_in_it(self) -> None:
        reader, writer = self.members()
        writer.run(self.org, SetRole(9, "owner", expect={}))
        assert reader.read(self.org) == {"9": OrgMember(account=9, role="owner", pending=True)}

    def test_removing_someone_not_in_the_org_is_refused(self) -> None:
        _, writer = self.members()
        with pytest.raises(WriteRefused):
            writer.run(self.org, Remove(7, expect={}))

    def test_a_write_to_an_org_that_cant_be_read_is_refused(self) -> None:
        _, writer = self.members()
        with pytest.raises(WriteRefused):
            writer.run("no-such-org", Invite(7, "member"))
