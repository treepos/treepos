"""The role a team member is read as: an org owner as a plain member of every team."""

from treepos.github.team_member.model import Role


def read_as(role: Role, *, owner: bool) -> Role:
    return "member" if owner else role
