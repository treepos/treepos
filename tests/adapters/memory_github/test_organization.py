"""The in-memory GitHub's org, against the organizations contract."""

from tests.contracts.organizations import ORG, OrganizationsContract

from treepos.adapters.memory_github.organization import OrgReader
from treepos.adapters.memory_github.store import MemoryGitHub
from treepos.github.organization.model import ADDRESS, Org


class TestMemoryOrganizations(OrganizationsContract):
    def reader(self) -> OrgReader:
        return OrgReader(MemoryGitHub(orgs=[ORG]))


def test_an_org_whose_plan_cant_be_seen_is_read_without_one() -> None:
    github = MemoryGitHub(orgs=[ORG])
    github.plans[ORG] = None
    assert OrgReader(github).read(ORG) == {ADDRESS: Org(plan=None)}
