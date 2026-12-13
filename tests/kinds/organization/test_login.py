"""An organization object's login on GitHub."""

import pytest
from tests.support.org import organization
from tests.support.trees import team
from tests.support.walk import built_ok

from treepos.kinds.organization.login import login, placed_login


def test_an_organizations_login_is_its_githubs() -> None:
    assert login(built_ok(organization())) == "acme"


def test_anything_else_has_no_login() -> None:
    with pytest.raises(TypeError, match="isn't an organization"):
        login(built_ok(team("devs")))


def test_an_organization_validated_has_its_login_and_anything_else_none() -> None:
    assert placed_login(built_ok(organization()).placed) == "acme"
    assert placed_login(built_ok(team("devs")).placed) is None
