"""How a repo's operations depend on others: each that writes a mark waits for the org to define
the mark properties, and, where the mark's owner is a repo the plan makes, for that repo, whose ID
it takes. A repo's own operations run in the order its diff gives them."""

from treepos.framework.object_type import Key
from treepos.github.mark_properties.order import DEFINED
from treepos.github.repository.address import at
from treepos.github.repository.marks import Marks
from treepos.github.repository.operations import (
    ArchiveRepo,
    CreateRepo,
    RepoOperation,
    SetMarks,
)
from treepos.github.repository.type_name import TYPE_NAME


def needs(operation: RepoOperation) -> tuple[Key, ...]:
    match operation:
        case CreateRepo(repo=repo) if repo.marks is not None:
            return (DEFINED, *_owner(repo.marks))
        case SetMarks(marks=marks) | ArchiveRepo(marks=marks):
            return (DEFINED, *_owner(marks))
        case _:
            return ()


def provides(operation: RepoOperation) -> tuple[Key, ...]:
    match operation:
        case CreateRepo(repo=repo):
            return ((TYPE_NAME, at(repo.name)),)
        case _:
            return ()


def _owner(marks: Marks) -> tuple[Key, ...]:
    """The repo whose ID `marks` need, where the plan makes it."""
    if marks.owner is not None or marks.owner_name is None:
        return ()
    return ((TYPE_NAME, at(marks.owner_name)),)
