"""A repo's marks as GitHub's custom property values, which a plan's operations carry and an
adapter writes as they are."""

from treepos.github.repository.marks import Marks
from treepos.github.repository.owner import Owner, PendingOwner, RepoOwner, value_of
from treepos.github.repository.repo_id import RepoId
from treepos.github.values.marks import FORMAT, HANDLE, MARKS, OWNER, STATUS


def values_of(marks: Marks | None) -> dict[str, str | RepoId]:
    """`marks` as GitHub's custom property values, an owner that's a repo as its ID: none for a
    repo with no marks, and a `ValueError` while the owner isn't worked out, which has none."""
    if marks is None:
        return {}
    if marks.owner is None:
        raise ValueError(f"repo {marks.handle}'s owner isn't worked out yet")
    return {
        OWNER: _owner(marks.owner),
        HANDLE: marks.handle,
        STATUS: marks.status,
        MARKS: FORMAT,
    }


def _owner(owner: Owner) -> str | RepoId:
    """`owner`'s value: a repo's ID, with its name where the plan names it, which it tells
    whoever reads it."""
    match owner:
        case PendingOwner(name=name):
            return RepoId(name)
        case RepoOwner(id=repo_id, name=str(name)):
            return RepoId(name, repo_id)
        case _:
            return value_of(owner)
