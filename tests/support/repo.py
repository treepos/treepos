"""A GitHub repo, its marks, and the marks as GitHub's custom property values, as a test of repo
operations writes them."""

from typing import Any

from treepos.core.paths import NodePath
from treepos.framework.run import Run
from treepos.github.repository.marks import Marks
from treepos.github.repository.model import Repo
from treepos.github.repository.owner import ORG

RUN = Run(NodePath(("acme",)))  # a run planning org acme
MARKS = Marks(ORG, "api")  # the marks of the org's repo `api`
VALUES = {  # MARKS as a repo holds them in GitHub
    "treepos_owner": "org",
    "treepos_handle": "api",
    "treepos_status": "managed",
    "treepos_marks": "1",
}


def repo(name: str = "api", **fields: Any) -> Repo:
    """The repo `name`, private with no topics, with `fields` over the rest of what it holds."""
    return Repo(name, **fields)
