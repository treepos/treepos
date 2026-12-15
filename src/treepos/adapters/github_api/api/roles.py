"""The roles GitHub's REST API names for an org's members: `MemberRole` is the one a list of
members is filtered by and a membership is set to, `InviteRole` the one an invitation is made
for and lists."""

from typing import Literal

type MemberRole = Literal["admin", "member"]
type InviteRole = Literal["admin", "direct_member"]
