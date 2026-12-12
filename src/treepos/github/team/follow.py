"""A live team once the plan's renames have run: GitHub keeps a child under its parent by ID."""

from dataclasses import replace

from treepos.framework.object_type import Renames
from treepos.github.team.model import Team
from treepos.github.type_names import TEAM as TYPE_NAME


def follow(live: Team, renames: Renames) -> Team:
    """`live`, under its parent's new slug if the plan renames the parent."""
    teams = renames.get(TYPE_NAME, {})
    if live.parent is None or live.parent not in teams:
        return live
    return replace(live, parent=teams[live.parent])
