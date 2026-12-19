"""A live team's access once the plan's renames have run: GitHub keeps it by the repo's ID and the
team's."""

from dataclasses import replace

from treepos.framework.object_type import Renames
from treepos.github.repository.address import at
from treepos.github.team_access.model import TeamAccess
from treepos.github.type_names import REPOSITORY, TEAM


def follow(live: TeamAccess, renames: Renames) -> TeamAccess:
    """`live`, on its repo's new name and in its team's new slug, where the plan renames them."""
    repos, teams = renames.get(REPOSITORY, {}), renames.get(TEAM, {})
    repo = repos.get(at(live.repo), live.repo)
    return replace(live, repo=repo, team=teams.get(live.team, live.team))
