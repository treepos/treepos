"""A team member as GitHub keeps them: the team's slug, their account's ID, and their role in it.

Treepos makes every member a plain member, since its teams have no maintainers.
"""

from dataclasses import dataclass
from typing import Literal, get_args

type Role = Literal["member", "maintainer"]
ROLES: tuple[Role, ...] = get_args(Role.__value__)


@dataclass(frozen=True)
class TeamMember:
    team: str  # the team's slug
    account: int  # GitHub's ID for the account, which is what config binds people by
    role: Role = "member"
