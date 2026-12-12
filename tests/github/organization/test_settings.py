"""An org read from GitHub's answer, with its plan and its settings."""

import pytest
from pydantic import ValidationError

from treepos.github.organization.settings import org_as_read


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
