"""How a repo's operations depend on others: each that writes a mark waits for the org to define
the mark properties, and, where the mark's owner is a repo the plan makes, for that repo's create
(`made.py`). A repo's own operations run in the order its diff gives them. A repo is where the plan
wants it, for what's written within it such as its rulesets, once it's made, renamed, made public or
private, restored from the archive, or its marks written, as in a claim, which makes it managed, so
what's within it is read from then."""

from treepos.framework.object_type import Key
from treepos.github.mark_properties.order import DEFINED
from treepos.github.repository.address import at
from treepos.github.repository.made import waits_for
from treepos.github.repository.operations import (
    ArchiveRepo,
    CreateRepo,
    RepoOperation,
    RestoreRepo,
    SetProperties,
    UpdateRepo,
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
        case UpdateRepo(name=name, changes=changes) if {"name", "visibility"} & changes.keys():
            renamed = changes.get("name")
            return ((TYPE_NAME, at(renamed if isinstance(renamed, str) else name)),)
        case RestoreRepo(name=name) | SetProperties(name=name):
            return ((TYPE_NAME, at(name)),)
        case _:
            return ()
