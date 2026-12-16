"""A ruleset's address: its repo's, as GitHub compares repo names, and its name."""

from treepos.github.repository.address import at
from treepos.github.ruleset.model import Ruleset


def address(ruleset: Ruleset) -> str:
    return f"{at(ruleset.repo)}/{ruleset.name}"
