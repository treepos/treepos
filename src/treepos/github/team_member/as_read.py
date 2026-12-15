"""A live team member as the model has it: an org owner read as a plain member, whatever role
GitHub lists them in, since GitHub lists owners as maintainers of the teams they're in and no write
could change it (unverified)."""

from dataclasses import replace

from treepos.github.team_member.model import TeamMember
from treepos.github.team_member.read_as import read_as


def as_read(member: TeamMember) -> TeamMember:
    return replace(member, role=read_as(member.role, owner=member.org_owner), org_owner=False)
