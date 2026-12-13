"""What a top file holds: an organization, and nothing else."""

from tests.support.runner_repo import acme
from tests.support.walk import built_ok, written

from treepos.kinds.organization.top import top_problem


def test_an_organization_is_a_top() -> None:
    assert top_problem(built_ok(acme())) is None


def test_any_other_kind_isnt() -> None:
    team = built_ok(written("team", "devs", github={"name": "devs"}))
    assert top_problem(team) == "the top file holds team, not organization"
