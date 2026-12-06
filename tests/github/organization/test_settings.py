"""An org read from GitHub's answer: an empty text as empty, an unanswered setting as unread, but
for a profile setting, which GitHub leaves out when it's empty."""

import pytest
from pydantic import ValidationError

from treepos.github.organization.provider import as_read
from treepos.github.organization.settings import org_as_read


def test_a_text_github_answers_as_null_is_empty() -> None:
    read = as_read({"description": None, "billing_email": None, "company": "Acme"})
    assert (read.description, read.billing_email, read.company) == ("", "", "Acme")


def test_a_profile_setting_github_leaves_out_is_empty_as_anyone_may_see_one() -> None:
    read = as_read({})
    assert (read.blog, read.email, read.name, read.twitter_username) == ("", "", "", "")


def test_a_setting_only_owners_see_that_github_leaves_out_is_unread() -> None:
    read = as_read({})
    assert (read.billing_email, read.web_commit_signoff_required) == (None, None)


def test_an_org_is_read_with_its_plan_and_settings_each_none_where_unanswered() -> None:
    org = org_as_read("team", {"default_repository_permission": "read"})
    assert (org.plan, org.default_repository_permission, org.members_can_create_repositories) == (
        "team",
        "read",
        None,
    )


def test_a_value_the_org_cant_hold_is_a_validation_error() -> None:
    with pytest.raises(ValidationError):
        org_as_read(None, {"default_repository_permission": "maintain"})
