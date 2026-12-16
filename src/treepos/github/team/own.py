"""A team's own settings: those a plan always sets, the rest being set only if declared."""

from treepos.github.team.provider import PROVIDER
from treepos.github.team.settings import SETTINGS

OWN = tuple(name for name in SETTINGS if name not in PROVIDER)
