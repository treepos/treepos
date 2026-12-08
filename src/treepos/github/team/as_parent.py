"""A wanted team while another is under it: closed, as GitHub nests no secret team."""

from dataclasses import replace

from treepos.github.team.model import Team


def as_parent(team: Team) -> Team:
    return replace(team, privacy="closed")
