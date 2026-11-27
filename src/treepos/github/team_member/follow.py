"""A live team member once the plan's renames have run: GitHub keeps them in the team by ID."""

from dataclasses import replace

from treepos.framework.object_type import Renames
from treepos.github.team.type_name import TYPE_NAME as TEAM
from treepos.github.team_member.model import TeamMember


def follow(live: TeamMember, renames: Renames) -> TeamMember:
    """`live`, in its team's new slug if the plan renames the team."""
    teams = renames.get(TEAM, {})
    return replace(live, team=teams[live.team]) if live.team in teams else live
