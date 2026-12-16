"""What every reader and writer of team members keeps: GitHub's rules for them.

A test marked `unverified` states a rule research doesn't record from GitHub's docs, to confirm
against a sandbox org; the rest are rules research records.
"""

from collections.abc import Iterable

import pytest

from treepos.github.org_member.model import OrgMember
from treepos.github.team.model import Team
from treepos.github.team_member.model import TeamMember
from treepos.github.team_member.operations import Add, Demote, Remove, TeamMemberOperation
from treepos.ports.github import Reader, ReadError, Writer, WriteRefused

ORG = "acme"
DEVS = Team(name="devs", privacy="secret")
ALICE, BOB = OrgMember(7, "member"), OrgMember(8, "member")


class TeamMembersContract:
    org = ORG  # the org it's run in: a sandbox's run sets its own

    def make(
        self, teams: Iterable[Team], members: Iterable[OrgMember], in_teams: Iterable[TeamMember]
    ) -> tuple[Reader[TeamMember], Writer[TeamMemberOperation]]:
        """A reader and a writer over org `self.org`, holding exactly these teams, org members
        and team members."""
        raise NotImplementedError

    def devs(self, *in_teams: TeamMember) -> tuple[Reader[TeamMember], Writer[TeamMemberOperation]]:
        """Team devs, with Alice and Bob in the org, and these in its teams."""
        return self.make((DEVS,), (ALICE, BOB), in_teams)

    def test_team_members_are_read_by_team_and_account_with_their_role(self) -> None:
        reader, _ = self.devs(TeamMember("devs", 7), TeamMember("devs", 8, "maintainer"))
        assert reader.read(self.org) == {
            "devs/7": TeamMember("devs", 7),
            "devs/8": TeamMember("devs", 8, "maintainer"),
        }

    @pytest.mark.unverified
    def test_an_org_owner_is_listed_in_the_role_the_team_holds_them_as_marked_an_owner(
        self,
    ) -> None:
        owner = OrgMember(9, "owner")
        reader, _ = self.make((DEVS,), (ALICE, owner), (TeamMember("devs", 9, "maintainer"),))
        assert reader.read(self.org) == {
            "devs/9": TeamMember("devs", 9, "maintainer", org_owner=True)
        }

    def test_someone_only_invited_to_the_org_is_read_as_pending_in_the_team(self) -> None:
        invited = OrgMember(9, "owner", pending=True)
        reader, _ = self.make((DEVS,), (ALICE, invited), (TeamMember("devs", 9, "maintainer"),))
        assert reader.read(self.org) == {"devs/9": TeamMember("devs", 9, pending=True)}

    def test_an_org_that_cant_be_read_is_a_read_error_never_one_with_no_team_members(
        self,
    ) -> None:
        reader, _ = self.devs()
        with pytest.raises(ReadError):
            reader.read("no-such-org")

    def test_someone_in_the_org_is_added_to_a_team_as_a_plain_member(self) -> None:
        reader, writer = self.devs()
        writer.run(self.org, Add("devs", 7))
        assert reader.read(self.org) == {"devs/7": TeamMember("devs", 7)}

    def test_adding_a_maintainer_makes_them_a_plain_member_as_adding_sets_the_role(self) -> None:
        reader, writer = self.devs(TeamMember("devs", 7, "maintainer"))
        writer.run(self.org, Add("devs", 7))
        assert reader.read(self.org)["devs/7"].role == "member"

    def test_a_maintainer_is_made_a_plain_member(self) -> None:
        reader, writer = self.devs(TeamMember("devs", 7, "maintainer"))
        writer.run(self.org, Demote("devs", 7, expect={}))
        assert reader.read(self.org)["devs/7"].role == "member"

    def test_a_team_member_is_removed(self) -> None:
        reader, writer = self.devs(TeamMember("devs", 7), TeamMember("devs", 8))
        writer.run(self.org, Remove("devs", 7, expect={}))
        assert set(reader.read(self.org)) == {"devs/8"}

    def test_making_someone_not_in_the_team_a_plain_member_adds_them(self) -> None:
        reader, writer = self.devs()
        writer.run(self.org, Demote("devs", 7, expect={}))
        assert reader.read(self.org) == {"devs/7": TeamMember("devs", 7)}

    @pytest.mark.unverified
    def test_removing_someone_not_in_the_team_leaves_it_as_it_was(self) -> None:
        reader, writer = self.devs(TeamMember("devs", 8))
        writer.run(self.org, Remove("devs", 7, expect={}))
        assert reader.read(self.org) == {"devs/8": TeamMember("devs", 8)}

    def test_adding_to_a_team_that_isnt_there_is_refused(self) -> None:
        _, writer = self.devs()
        with pytest.raises(WriteRefused):
            writer.run(self.org, Add("ops", 7))

    def test_a_write_to_an_org_that_cant_be_read_is_refused(self) -> None:
        _, writer = self.devs()
        with pytest.raises(WriteRefused):
            writer.run("no-such-org", Add("devs", 7))
