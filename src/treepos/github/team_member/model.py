"""A team member as GitHub keeps them: the team's slug, their account's ID, and their role in it,
or that they're invited to the team and haven't accepted. `org_owner` is the one thing an adapter
adds: that the account owns the org, which GitHub lists as a maintainer of every team they're
in."""

from dataclasses import dataclass
from typing import Literal, get_args

type Role = Literal["member", "maintainer"]
ROLES: tuple[Role, ...] = get_args(Role.__value__)
MEMBER: Role = "member"
MAINTAINER: Role = "maintainer"


@dataclass(frozen=True)
class TeamMember:
    team: str  # the team's slug
    account: int  # GitHub's ID for the account, which is what config binds people by
    role: Role = "member"
    pending: bool = False  # invited, and not yet accepted
    org_owner: bool = False  # as the org's members list them, as read before `as_read`
