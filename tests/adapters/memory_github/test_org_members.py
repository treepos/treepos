"""The in-memory GitHub's org members, against the org members contract."""

from collections.abc import Iterable

import pytest
from tests.contracts.org_members import ORG, OrgMembersContract

from treepos.adapters.memory_github.org_members import OrgMembersReader, OrgMembersWriter
from treepos.adapters.memory_github.store import MemoryGitHub
from treepos.adapters.memory_github.team_members import TeamMembersReader
from treepos.github.org_member.model import OrgMember
from treepos.github.org_member.operations import Invite, OrgMemberOperation, Remove, SetRole
from treepos.github.team.model import Team
from treepos.github.team_member.model import TeamMember
from treepos.ports.github import Reader, Writer, WriteRefused


class TestMemoryOrgMembers(OrgMembersContract):
    def make(
        self, members: Iterable[OrgMember]
    ) -> tuple[Reader[OrgMember], Writer[OrgMemberOperation]]:
        github = MemoryGitHub(orgs=[ORG])
        github.seed_members(ORG, members)
        return OrgMembersReader(github), OrgMembersWriter(github)


def test_an_invitation_accepted_makes_a_member() -> None:
    github = MemoryGitHub(orgs=[ORG])
    OrgMembersWriter(github).run(ORG, Invite(7, "member"))
    github.accept(ORG, 7)
    assert OrgMembersReader(github).read(ORG) == {"7": OrgMember(account=7, role="member")}


def test_someone_removed_from_the_org_is_out_of_its_teams_even_once_back() -> None:
    github = MemoryGitHub(orgs=[ORG])
    github.seed_teams(ORG, [Team(name="devs", privacy="secret")])
    github.seed_members(ORG, [OrgMember(7, "member")])
    github.seed_team_members(ORG, [TeamMember("devs", 7)])
    OrgMembersWriter(github).run(ORG, Remove(7, expect={}))
    OrgMembersWriter(github).run(ORG, Invite(7, "member"))
    assert TeamMembersReader(github).read(ORG) == {}


def test_the_role_of_someone_only_invited_isnt_set_as_what_github_does_isnt_recorded() -> None:
    github = MemoryGitHub(orgs=[ORG])
    github.seed_members(ORG, [OrgMember(9, "member", pending=True)])
    with pytest.raises(WriteRefused, match="account 9 is only invited"):
        OrgMembersWriter(github).run(ORG, SetRole(9, "owner", expect={}))
