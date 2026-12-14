"""The forms of the run's settings that the command line checks as it reads each, beside the
credential's own (`credential.py`): the tree's ID, and a machine account's login."""

from treepos.github.values.login import login
from treepos.github.values.tree_id import tree_id

__all__ = ["login", "tree_id"]
