"""A GitHub repo and the tree that marks it, as a test of repo operations writes them."""

from typing import Any

from treepos.core.paths import NodePath
from treepos.framework.run import Run
from treepos.github.repository.marks import Marks
from treepos.github.repository.model import Repo
from treepos.github.repository.owner import ORG

TREE_ID = "812044"  # the tree's ID, as a runner object declares it
RUN = Run(TREE_ID, NodePath(("acme",)))  # a run of that tree, planning org acme
MARKS = Marks(TREE_ID, ORG, "api")  # the marks the tree puts on its org's repo `api`


def repo(name: str = "api", **fields: Any) -> Repo:
    """The repo `name`, private with no topics, with `fields` over the rest of what it holds."""
    return Repo(name, **fields)
