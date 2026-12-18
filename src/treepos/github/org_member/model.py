"""An org member as GitHub keeps them: their account's ID, their role, and whether they're only
invited so far, an invitation they haven't accepted."""

from dataclasses import dataclass
from typing import Literal, get_args

type Role = Literal["member", "owner"]
ROLES: tuple[Role, ...] = get_args(Role.__value__)


@dataclass(frozen=True)
class OrgMember:
    account: int  # GitHub's ID for the account, which stays the same when its login changes
    role: Role
    pending: bool = False  # invited, and not yet accepted
