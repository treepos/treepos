"""A live team once the plan's renames have run: GitHub keeps a child under its parent by ID."""

from collections.abc import Mapping
from dataclasses import replace

from treepos.github.team.model import Team


def follow(live: Team, renames: Mapping[str, str]) -> Team:
    """`live`, under its parent's new slug if the plan renames the parent."""
    if live.parent is None or live.parent not in renames:
        return live
    return replace(live, parent=renames[live.parent])
