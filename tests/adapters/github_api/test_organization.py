"""The org over GitHub's API: the reader and writer, run over a fake of the client protocol,
against the organizations contract, a failed read a `ReadError`, a refused write a
`WriteRefused`."""

import pytest
from tests.contracts.organizations import ORG, OrganizationsContract
from tests.support.api_errors import bad_gateway, unprocessable
from tests.support.fake_github_api.organization import FakeOrgApi
from tests.support.fake_github_api.shared import SharedFake

from treepos.adapters.github_api.organization import OrgReader, OrgWriter
from treepos.github.organization.model import ADDRESS
from treepos.github.organization.operations import UpdateOrg
from treepos.github.organization.settings import CREATES_PRIVATE, CREATES_PUBLIC, CREATING
from treepos.ports.github import ReadError, WriteRefused


class TestApiOrganizations(OrganizationsContract):
    def make(self) -> tuple[OrgReader, OrgWriter]:
        api = FakeOrgApi(SharedFake(ORG))
        return OrgReader(api), OrgWriter(api)


def test_the_org_is_read_with_no_plan_where_it_cant_be_seen() -> None:
    api = FakeOrgApi(SharedFake(ORG))
    api.shared.github.plans[ORG] = None
    assert OrgReader(api).read(ORG)[ADDRESS].plan is None


def test_a_failed_read_is_a_read_error_saying_why() -> None:
    api = FakeOrgApi(SharedFake(ORG))
    api.shared.fail(bad_gateway())
    with pytest.raises(ReadError, match="acme can't be read: GitHub answered 502"):
        OrgReader(api).read(ORG)


def test_a_value_the_org_cant_hold_in_the_answer_is_a_read_error_naming_the_setting() -> None:
    api = FakeOrgApi(SharedFake(ORG))
    api.shared.github.settings(ORG)["default_repository_permission"] = "maintain"
    with pytest.raises(ReadError, match="acme's default_repository_permission can't be read"):
        OrgReader(api).read(ORG)


def test_a_text_setting_is_changed_as_github_takes_it() -> None:
    api = FakeOrgApi(SharedFake(ORG))
    OrgWriter(api).run(ORG, UpdateOrg({"blog": "https://acme.test"}, {}))
    assert api.org(ORG).settings["blog"] == "https://acme.test"


def test_members_creating_repos_is_turned_on_public_first_with_the_orgs_other_changes() -> None:
    api = FakeOrgApi(SharedFake(ORG))
    api.shared.github.settings(ORG).update(dict.fromkeys(CREATING, False))
    changes = {"blog": "https://acme.test", **dict.fromkeys(CREATING, True)}
    OrgWriter(api).run(ORG, UpdateOrg(changes, {}))
    assert api.shared.writes == [
        ("update_org", ORG, {"blog": "https://acme.test", CREATES_PUBLIC: True}),
        ("update_org", ORG, {CREATES_PRIVATE: True}),
    ]


def test_members_creating_repos_is_turned_off_in_one_update() -> None:
    api = FakeOrgApi(SharedFake(ORG))
    changes = dict.fromkeys(CREATING, False)
    OrgWriter(api).run(ORG, UpdateOrg(changes, {}))
    assert api.shared.writes == [("update_org", ORG, changes)]


def test_a_refusal_is_a_write_refused() -> None:
    api = FakeOrgApi(SharedFake(ORG))
    api.shared.fail(unprocessable(), on=["update_org"])
    with pytest.raises(WriteRefused, match="422"):
        OrgWriter(api).run(ORG, UpdateOrg({"blog": ""}, {}))
