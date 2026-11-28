"""The role a team member is read as: an org owner as a plain member of every team, since GitHub
lists owners as maintainers of the teams they're in and no write could change it (unverified)."""

from treepos.github.team_member.model import Role


def read_as(role: Role, *, owner: bool) -> Role:
    return "member" if owner else role
