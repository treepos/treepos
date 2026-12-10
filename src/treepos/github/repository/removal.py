"""Removing a repo: archived and marked removed, never deleted.

A repo the tree marks keeps its marks, `removed`. One it never marked, unmarked or another tree's,
is marked as the tree's, owned by its org, with the handle `repo-` and its ID, so it's never
taken for a stray again; a declaration of its name claims it. One already archived is only marked,
and one the tree already marks removed is left as it is. Each expects the marks it read, and an
archive the repo unarchived, so marks changed since are never written over.
"""

from collections.abc import Sequence
from dataclasses import replace

from treepos.github.repository.marks import Marks
from treepos.github.repository.model import Repo
from treepos.github.repository.operations import ArchiveRepo, RepoOperation, SetMarks
from treepos.github.repository.owner import ORG


def remove(live: Sequence[Repo]) -> tuple[RepoOperation, ...]:
    """The live repos nobody declares, removed."""
    return tuple(operation for repo in live for operation in _remove(repo))


def _remove(repo: Repo) -> tuple[RepoOperation, ...]:
    """`repo` removed: archived and marked, or only marked if it's archived, or nothing if the
    tree has removed it already."""
    marks = removed_marks(repo)
    if repo.archived and repo.marks == marks:
        return ()
    if repo.archived:
        return (SetMarks(repo.name, marks, expect=marked(repo)),)
    return (ArchiveRepo(repo.name, marks, expect=marked(repo) | {"archived": False}),)


def marked(repo: Repo) -> dict[str, object]:
    """What a write of `repo`'s marks expects still holds: its ID, and the marks it has."""
    return {"id": repo.id, "marks": repo.marks}


def removed_marks(repo: Repo) -> Marks:
    """The marks `repo` has once the tree that reads it removes it."""
    tree = repo.read_by
    if tree is None:
        raise ValueError(f"repo {repo.name} is removed by no tree: a live repo is read by one")
    if repo.marks is not None and repo.marks.tree == tree:
        return replace(repo.marks, status="removed")
    return Marks(tree, ORG, f"repo-{repo.id}", "removed")
