"""A wanted team while another is under it: one that nests (`nesting.py`)."""

from dataclasses import replace

from treepos.github.team.model import Team
from treepos.github.team.nesting import NESTS


def as_parent(team: Team) -> Team:
    return replace(team, privacy=NESTS)
