"""How a team member's operations sit in a plan, and what they're within.

Someone is added only once their team is there and they're in the org, invited at least; a
maintainer is made a plain member once their team is where the plan expects it, such as renamed.
A membership is within its team and the member's org membership, either of which GitHub removes
it with; each one nobody declares is removed on its own.
"""

from collections.abc import Sequence

from treepos.framework.object_type import Key
from treepos.framework.run import Run
from treepos.github.org_member.type_name import TYPE_NAME as ORG_MEMBER
from treepos.github.team.type_name import TYPE_NAME as TEAM
from treepos.github.team_member.diff import seen
from treepos.github.team_member.model import TeamMember
from treepos.github.team_member.operations import Add, Remove, TeamMemberOperation


def needs(operation: TeamMemberOperation) -> tuple[Key, ...]:
    team: Key = (TEAM, operation.team)
    return (team, (ORG_MEMBER, str(operation.account))) if isinstance(operation, Add) else (team,)


def within(member: TeamMember) -> tuple[Key, ...]:
    return ((TEAM, member.team), (ORG_MEMBER, str(member.account)))


def remove(live: Sequence[TeamMember], run: Run) -> tuple[Remove, ...]:
    """Remove each membership nobody declares, expecting it as seen."""
    return tuple(Remove(member.team, member.account, expect=seen(member)) for member in live)
