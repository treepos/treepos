"""How a repo's operations depend on others: each that writes a mark waits for the org to define
the mark properties, and, where the mark's owner is a repo the plan makes, for that repo's create
(`made.py`). A repo's own operations run in the order its diff gives them."""

from treepos.framework.object_type import Key
from treepos.github.mark_properties.order import DEFINED
from treepos.github.repository.address import at
from treepos.github.repository.made import waits_for
from treepos.github.repository.operations import (
    ArchiveRepo,
    CreateRepo,
    RepoOperation,
    SetProperties,
)
from treepos.github.type_names import REPOSITORY as TYPE_NAME


def needs(operation: RepoOperation) -> tuple[Key, ...]:
    match operation:
        case (
            CreateRepo(properties=values)
            | SetProperties(properties=values)
            | ArchiveRepo(properties=values)
        ) if values:
            return (DEFINED, *waits_for(values))
        case _:
            return ()


def provides(operation: RepoOperation) -> tuple[Key, ...]:
    match operation:
        case CreateRepo(repo=repo):
            return ((TYPE_NAME, at(repo.name)),)
        case _:
            return ()
