"""`team_access`: a team, by its GitHub name, and the role it holds on the repo."""

import pytest
from pydantic import ValidationError

from treepos.github.team_access.model import ROLES
from treepos.kinds.team_access.spec import TeamAccessSpec


@pytest.mark.parametrize("role", ROLES)
def test_a_team_may_hold_any_role_github_has(role: str) -> None:
    spec = TeamAccessSpec.model_validate({"github": {"team": "devs", "role": role}})
    assert (spec.github.team, spec.github.role) == ("devs", role)


@pytest.mark.parametrize("role", ["pull", "push", "release-manager", "Write"])
def test_a_role_that_isnt_githubs_own_name_for_one_is_refused(role: str) -> None:
    with pytest.raises(ValidationError):
        TeamAccessSpec.model_validate({"github": {"team": "devs", "role": role}})


def test_its_team_and_role_are_required() -> None:
    with pytest.raises(ValidationError):
        TeamAccessSpec.model_validate({"github": {"team": "devs"}})
    with pytest.raises(ValidationError):
        TeamAccessSpec.model_validate({"github": {"role": "read"}})
