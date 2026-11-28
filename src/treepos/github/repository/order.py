"""How a repo's operations depend on others: each that writes a mark waits for the org to define
the mark properties, and a repo's own operations run in the order its diff gives them."""

from treepos.framework.object_type import Key
from treepos.github.mark_properties.order import DEFINED
from treepos.github.repository.operations import (
    ArchiveRepo,
    CreateRepo,
    RepoOperation,
    SetMarks,
)


def needs(operation: RepoOperation) -> tuple[Key, ...]:
    match operation:
        case CreateRepo(repo=repo) if repo.marks is not None:
            return (DEFINED,)
        case SetMarks() | ArchiveRepo():
            return (DEFINED,)
        case _:
            return ()
