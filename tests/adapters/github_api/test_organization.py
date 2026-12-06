"""The org over GitHub's API: the reader and writer, run over a fake of the client protocol,
against the organizations contract, a failed read a `ReadError`, a refused write a
`WriteRefused`."""

import pytest
from tests.contracts.organizations import ORG, OrganizationsContract
from tests.support.api_errors import bad_gateway, unprocessable
from tests.support.fake_github_api import FakeGitHubApi

from treepos.adapters.github_api.organization import OrgReader, OrgWriter
from treepos.github.organization.model import ADDRESS
from treepos.github.organization.operations import UpdateOrg
from treepos.ports.github import ReadError, WriteRefused


class TestApiOrganizations(OrganizationsContract):
    def make(self) -> tuple[OrgReader, OrgWriter]:
        api = FakeGitHubApi(ORG)
        return OrgReader(api), OrgWriter(api)


def test_the_org_is_read_with_no_plan_where_it_cant_be_seen() -> None:
    api = FakeGitHubApi(ORG)
    api.github.plans[ORG] = None
    assert OrgReader(api).read(ORG)[ADDRESS].plan is None


def test_an_empty_profile_setting_github_leaves_out_is_read_as_empty() -> None:
    api = FakeGitHubApi(ORG)  # a new org's blog is empty, so left out
    assert OrgReader(api).read(ORG)[ADDRESS].provider.blog == ""


def test_a_failed_read_is_a_read_error_saying_why() -> None:
    api = FakeGitHubApi(ORG)
    api.fail(bad_gateway())
    with pytest.raises(ReadError, match="acme can't be read: GitHub answered 502"):
        OrgReader(api).read(ORG)


def test_a_value_the_org_cant_hold_in_the_answer_is_a_read_error_naming_the_setting() -> None:
    api = FakeGitHubApi(ORG)
    api.github.settings(ORG)["default_repository_permission"] = "maintain"
    with pytest.raises(ReadError, match="acme's default_repository_permission can't be read"):
        OrgReader(api).read(ORG)


def test_a_text_setting_is_changed_as_github_takes_it() -> None:
    api = FakeGitHubApi(ORG)
    OrgWriter(api).run(ORG, UpdateOrg({"blog": "https://acme.test"}, {}))
    assert api.org(ORG).settings["blog"] == "https://acme.test"


def test_a_refusal_is_a_write_refused() -> None:
    api = FakeGitHubApi(ORG)
    api.fail(unprocessable(), on=["update_org"])
    with pytest.raises(WriteRefused, match="422"):
        OrgWriter(api).run(ORG, UpdateOrg({"blog": ""}, {}))
