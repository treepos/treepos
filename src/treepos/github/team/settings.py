"""A team's settings, by field name."""

from dataclasses import fields

from treepos.github.team.model import Team

SETTINGS = tuple(f.name for f in fields(Team) if f.name != "id")  # the fields an update may change
