"""A GitHub repo and the tree that marks it, as a test of repo operations writes them."""

from typing import Any

from treepos.github.repository.marks import Marks
from treepos.github.repository.model import Placing, Repo

TREE = Placing("812044", "812044")
MARKS = Marks("812044", "812044", "api")  # the marks the tree puts on its repo `api`


def repo(name: str = "api", **fields: Any) -> Repo:
    """The repo `name`, private with no topics, with `fields` over the rest of what it holds."""
    return Repo(name, **fields)
