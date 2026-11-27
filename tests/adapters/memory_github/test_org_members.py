"""The in-memory GitHub's org members, against the org members contract."""

from collections.abc import Iterable

from tests.contracts.org_members import ORG, OrgMembersContract

from treepos.adapters.memory_github.org_members import OrgMembersReader, OrgMembersWriter
from treepos.adapters.memory_github.store import MemoryGitHub
from treepos.github.org_member.model import OrgMember
from treepos.github.org_member.operations import Invite, OrgMemberOperation
from treepos.ports.github import Reader, Writer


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
