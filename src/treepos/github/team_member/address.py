"""A team member's address: their team's slug and their account's ID, which tell two apart."""

from treepos.github.team_member.model import TeamMember


def address(member: TeamMember) -> str:
    return f"{member.team}/{member.account}"
