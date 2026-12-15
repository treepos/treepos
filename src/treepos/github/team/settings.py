"""A team's settings, the ones config sets."""

from dataclasses import fields

from treepos.github.team.model import Team

SETTINGS = tuple(f.name for f in fields(Team) if f.name != "id")  # the fields an update may change
