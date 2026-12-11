"""An org's provider settings read from GitHub's answer: an empty text as empty, an unanswered
setting as unread, but for a profile setting, which GitHub leaves out when it's empty."""

import pytest

from treepos.github.organization.provider import PROFILE, as_read


def test_a_text_github_answers_as_null_is_empty() -> None:
    read = as_read({"description": None, "billing_email": None, "company": "Acme"})
    assert (read.description, read.billing_email, read.company) == ("", "", "Acme")


@pytest.mark.parametrize("name", PROFILE)
def test_a_profile_setting_github_leaves_out_is_empty_as_anyone_may_see_one(name: str) -> None:
    assert getattr(as_read({}), name) == ""


def test_a_setting_only_owners_see_that_github_leaves_out_is_unread() -> None:
    read = as_read({})
    assert (read.billing_email, read.web_commit_signoff_required) == (None, None)
