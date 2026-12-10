"""The org's diff and removal: a declared setting that differs from what was read is changed,
expecting what was read; one the account couldn't see is never written; an org is never
removed."""

from tests.support.repo import RUN

from treepos.github.organization.diff import diff, remove
from treepos.github.organization.model import ADDRESS, Org
from treepos.github.organization.object_type import ORG_TYPE
from treepos.github.organization.operations import UpdateOrg
from treepos.github.organization.provider import OrgProviderSettings

LIVE = Org(
    plan="free",
    default_repository_permission="read",
    members_can_create_repositories=True,
    provider=OrgProviderSettings(blog="", billing_email="billing@acme.test", email=""),
)


def test_an_org_is_at_its_one_address_whatever_its_plan() -> None:
    assert (ORG_TYPE.address(Org()), ORG_TYPE.address(Org(plan="team"))) == (ADDRESS, ADDRESS)


def test_what_a_tree_declares_and_github_has_otherwise_is_changed_expecting_what_was_read() -> None:
    desired = Org(
        default_repository_permission="none",
        members_can_create_repositories=True,  # as it is
        provider=OrgProviderSettings(blog="https://acme.test"),
    )
    assert diff(desired, LIVE) == (
        UpdateOrg(
            {"default_repository_permission": "none", "blog": "https://acme.test"},
            {"default_repository_permission": "read", "blog": ""},
        ),
    )


def test_the_billing_email_is_changed_but_never_copied_into_what_a_plan_expects() -> None:
    desired = Org(provider=OrgProviderSettings(billing_email="money@acme.test"))
    assert diff(desired, LIVE) == (UpdateOrg({"billing_email": "money@acme.test"}, {}),)


def test_what_a_tree_leaves_out_is_never_planned() -> None:
    assert diff(Org(), LIVE) == ()


def test_what_the_account_couldnt_see_is_never_planned() -> None:
    unseen = Org(provider=OrgProviderSettings(company="Acme"))  # LIVE's company wasn't read
    assert diff(unseen, LIVE) == ()


def test_an_org_unread_is_never_made() -> None:
    assert diff(Org(), None) == ()


def test_an_org_is_never_removed() -> None:
    assert remove([LIVE], RUN) == ()
