"""How a team's access's operations sit in a plan, and what they're within.

A team is given a role on a repo once both are where the plan wants them: the repo made or renamed,
the team made or renamed. Its access is within its repo and its team, either of which GitHub removes
it with, and an archived repo keeps its teams' access (unverified); each grant nobody declares is
revoked on its own.
"""

from collections.abc import Sequence

from treepos.framework.object_type import Key
from treepos.framework.run import Run
from treepos.github.repository.address import at
from treepos.github.team_access.diff import seen
from treepos.github.team_access.model import TeamAccess
from treepos.github.team_access.operations import Revoke, TeamAccessOperation
from treepos.github.type_names import REPOSITORY, TEAM


def needs(operation: TeamAccessOperation) -> tuple[Key, ...]:
    return ((REPOSITORY, at(operation.repo)), (TEAM, operation.team))


def within(access: TeamAccess) -> tuple[Key, ...]:
    return ((REPOSITORY, at(access.repo)), (TEAM, access.team))


def remove(live: Sequence[TeamAccess], run: Run) -> tuple[Revoke, ...]:
    """Revoke each team's access nobody declares, expecting it as seen."""
    return tuple(Revoke(access.repo, access.team, expect=seen(access)) for access in live)
