"""A team's access's address: its repo's, as GitHub compares repo names, and its team's slug."""

from treepos.github.team_access.address import address
from treepos.github.team_access.model import TeamAccess


def test_it_is_the_repos_address_and_the_teams_slug() -> None:
    assert address(TeamAccess("API", "devs", "write")) == "api/devs"
