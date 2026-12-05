"""The in-memory GitHub's org, against the organizations contract."""

import pytest
from tests.contracts.organizations import ORG, OrganizationsContract

from treepos.adapters.memory_github.organization import OrgReader, OrgWriter
from treepos.adapters.memory_github.store import MemoryGitHub
from treepos.github.organization.model import ADDRESS
from treepos.github.organization.operations import UpdateOrg
from treepos.ports.github import WriteRefused


class TestMemoryOrganizations(OrganizationsContract):
    def make(self) -> tuple[OrgReader, OrgWriter]:
        github = MemoryGitHub(orgs=[ORG])
        return OrgReader(github), OrgWriter(github)


def test_an_org_whose_plan_cant_be_seen_is_read_without_one() -> None:
    github = MemoryGitHub(orgs=[ORG])
    github.plans[ORG] = None
    assert OrgReader(github).read(ORG)[ADDRESS].plan is None


def test_a_new_org_has_githubs_settings_for_one() -> None:
    org = OrgReader(MemoryGitHub(orgs=[ORG])).read(ORG)[ADDRESS]
    assert (org.default_repository_permission, org.members_can_create_repositories) == (
        "read",
        True,
    )
    assert org.provider.name == ""


def test_a_setting_the_org_doesnt_have_is_refused() -> None:
    with pytest.raises(WriteRefused, match="visibility can't be changed here"):
        OrgWriter(MemoryGitHub(orgs=[ORG])).run(ORG, UpdateOrg({"visibility": "public"}, {}))
