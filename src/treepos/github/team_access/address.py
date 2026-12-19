"""A team's access's address: its repo's, as GitHub compares repo names, and its team's slug."""

from treepos.github.repository.address import at
from treepos.github.team_access.model import TeamAccess


def address(access: TeamAccess) -> str:
    return f"{at(access.repo)}/{access.team}"
