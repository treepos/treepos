"""A team's access to a repo as GitHub keeps it: the repo's name, the team's slug, and the role the
team holds on the repo, as GitHub names it when it reads one."""

from dataclasses import dataclass
from typing import Literal, get_args

type Role = Literal["read", "triage", "write", "maintain", "admin"]
ROLES: tuple[Role, ...] = get_args(Role.__value__)


@dataclass(frozen=True)
class TeamAccess:
    repo: str  # the repo's name
    team: str  # the team's slug
    role: Role
