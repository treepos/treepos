"""What every reader and writer of team members keeps: GitHub's rules for them.

Its people are attributes, so a run with few real accounts names its own: `alice`, an org member,
and `carol`, someone not in the org, may be one account, and `owner` is an org owner, which GitHub
lists in a team as a maintainer, so a test holds it as one. A test that needs a second person in a
team besides Alice has the owner, read as one, so it leans on the `unverified` rule of how an owner
reads. A test marked `unverified` states a rule research doesn't record from GitHub's docs, to
confirm against a sandbox org; the rest are rules research records.
"""

from collections.abc import Iterable

import pytest

from tests.contracts.settling import Settles
from treepos.github.org_member.model import OrgMember
from treepos.github.team.model import Team
from treepos.github.team_member.model import TeamMember
from treepos.github.team_member.operations import Add, Demote, Remove, TeamMemberOperation
from treepos.ports.github import Reader, ReadError, Writer, WriteRefused

ORG = "acme"
DEVS = Team(name="devs", privacy="secret")


class TeamMembersContract(Settles):
    org = ORG  # the org it's run in: a sandbox's run sets its own
    alice, owner, carol = 7, 9, 10  # account IDs: a sandbox's run sets its own

    def make(
        self, teams: Iterable[Team], members: Iterable[OrgMember], in_teams: Iterable[TeamMember]
    ) -> tuple[Reader[TeamMember], Writer[TeamMemberOperation]]:
        """A reader and a writer over org `self.org`, holding exactly these teams, org members
        and team members."""
        raise NotImplementedError

    def devs(self, *in_teams: TeamMember) -> tuple[Reader[TeamMember], Writer[TeamMemberOperation]]:
        """Team devs, with Alice a member of the org and its owner, and these in its teams."""
        members = (OrgMember(self.alice, "member"), OrgMember(self.owner, "owner"))
        return self.make((DEVS,), members, in_teams)

    def reads(self, reader: Reader[TeamMember], *in_teams: TeamMember) -> None:
        """The org's teams read as holding exactly these, once GitHub shows them."""
        wanted = {f"{m.team}/{m.account}": m for m in in_teams}
        self.settled(lambda: _equal(reader.read(self.org), wanted))

    def test_team_members_are_read_by_team_and_account_with_their_role(self) -> None:
        reader, _ = self.devs(TeamMember("devs", self.alice, "maintainer"))
        self.reads(reader, TeamMember("devs", self.alice, "maintainer"))

    @pytest.mark.unverified
    def test_an_org_owner_is_listed_in_the_role_the_team_holds_them_as_marked_an_owner(
        self,
    ) -> None:
        held = TeamMember("devs", self.owner, "maintainer")
        reader, _ = self.make((DEVS,), (OrgMember(self.owner, "owner"),), (held,))
        self.reads(reader, TeamMember("devs", self.owner, "maintainer", org_owner=True))

    @pytest.mark.unverified
    def test_someone_only_invited_to_the_org_is_read_as_pending_in_the_team(self) -> None:
        invited = OrgMember(self.carol, "owner", pending=True)
        reader, _ = self.make((DEVS,), (invited,), (TeamMember("devs", self.carol, "maintainer"),))
        self.reads(reader, TeamMember("devs", self.carol, pending=True))

    def test_an_org_that_cant_be_read_is_a_read_error_never_one_with_no_team_members(
        self,
    ) -> None:
        reader, _ = self.devs()
        with pytest.raises(ReadError):
            reader.read("no-such-org")

    def test_someone_in_the_org_is_added_to_a_team_as_a_plain_member(self) -> None:
        reader, writer = self.devs()
        writer.run(self.org, Add("devs", self.alice))
        self.reads(reader, TeamMember("devs", self.alice))

    @pytest.mark.unverified
    def test_someone_not_in_the_org_added_to_a_team_is_read_as_pending_in_it(self) -> None:
        reader, writer = self.make((DEVS,), (), ())
        writer.run(self.org, Add("devs", self.carol))
        self.reads(reader, TeamMember("devs", self.carol, pending=True))

    @pytest.mark.unverified
    def test_removing_someone_pending_in_a_team_cancels_their_invitation_to_it(self) -> None:
        reader, writer = self.make((DEVS,), (), ())
        writer.run(self.org, Add("devs", self.carol))
        self.reads(reader, TeamMember("devs", self.carol, pending=True))
        writer.run(self.org, Remove("devs", self.carol, expect={}))
        self.reads(reader)

    @pytest.mark.unverified
    def test_someone_in_a_team_only_through_its_child_team_isnt_read_in_it(self) -> None:
        eng, devs = Team("eng", "closed"), Team("devs", "closed", parent="eng")
        member = OrgMember(self.alice, "member")
        reader, _ = self.make((eng, devs), (member,), (TeamMember("devs", self.alice),))
        self.reads(reader, TeamMember("devs", self.alice))

    def test_adding_a_maintainer_makes_them_a_plain_member_as_adding_sets_the_role(self) -> None:
        reader, writer = self.devs(TeamMember("devs", self.alice, "maintainer"))
        writer.run(self.org, Add("devs", self.alice))
        self.reads(reader, TeamMember("devs", self.alice))

    def test_a_maintainer_is_made_a_plain_member(self) -> None:
        reader, writer = self.devs(TeamMember("devs", self.alice, "maintainer"))
        writer.run(self.org, Demote("devs", self.alice, expect={}))
        self.reads(reader, TeamMember("devs", self.alice))

    def test_a_team_member_is_removed(self) -> None:
        owner = TeamMember("devs", self.owner, "maintainer")
        reader, writer = self.devs(TeamMember("devs", self.alice), owner)
        writer.run(self.org, Remove("devs", self.alice, expect={}))
        self.reads(reader, TeamMember("devs", self.owner, "maintainer", org_owner=True))

    def test_making_someone_not_in_the_team_a_plain_member_adds_them(self) -> None:
        reader, writer = self.devs()
        writer.run(self.org, Demote("devs", self.alice, expect={}))
        self.reads(reader, TeamMember("devs", self.alice))

    @pytest.mark.unverified
    def test_removing_someone_not_in_the_team_leaves_it_as_it_was(self) -> None:
        reader, writer = self.devs(TeamMember("devs", self.owner, "maintainer"))
        writer.run(self.org, Remove("devs", self.alice, expect={}))
        self.reads(reader, TeamMember("devs", self.owner, "maintainer", org_owner=True))

    def test_adding_to_a_team_that_isnt_there_is_refused(self) -> None:
        _, writer = self.devs()
        with pytest.raises(WriteRefused):
            writer.run(self.org, Add("ops", self.alice))

    def test_a_write_to_an_org_that_cant_be_read_is_refused(self) -> None:
        _, writer = self.devs()
        with pytest.raises(WriteRefused):
            writer.run("no-such-org", Add("devs", self.alice))


def _equal(read: object, wanted: object) -> None:
    assert read == wanted
