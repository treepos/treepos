"""Removing a repo: archived and marked removed, never deleted.

A repo with marks keeps them, `removed`. An unmarked one is marked owned by its org, with the handle
`repo-` and its ID, so it's never taken for a stray again; a declaration of its name claims it. One
already archived is only marked, and one already marked removed is left as it is. Each expects the
marks it read, and an archive the repo unarchived, so marks changed since are never written over.
"""

from collections.abc import Sequence
from dataclasses import replace

from treepos.framework.run import Run
from treepos.github.repository.marks import Marks
from treepos.github.repository.model import Repo
from treepos.github.repository.operations import ArchiveRepo, RepoOperation, SetProperties
from treepos.github.repository.owner import ORG
from treepos.github.repository.property_values import values_of
from treepos.github.values.marks import REMOVED


def remove(live: Sequence[Repo], run: Run) -> tuple[RepoOperation, ...]:
    """The live repos nobody declares, removed."""
    return tuple(operation for repo in live for operation in _remove(repo))


def _remove(repo: Repo) -> tuple[RepoOperation, ...]:
    """`repo` removed: archived and marked, or only marked if it's archived, or nothing if it's
    marked removed already."""
    marks = removed_marks(repo)
    if repo.archived and repo.marks == marks:
        return ()
    if repo.archived:
        return (SetProperties(repo.name, values_of(marks), expect=marked(repo)),)
    expect = marked(repo) | {"archived": False}
    return (ArchiveRepo(repo.name, values_of(marks), expect=expect),)


def marked(repo: Repo) -> dict[str, object]:
    """What a write of `repo`'s marks expects still holds: its ID, and the marks it has."""
    return {"id": repo.id, "marks": repo.marks}


def removed_marks(repo: Repo) -> Marks:
    """The marks `repo` has once it's removed."""
    if repo.marks is not None:
        return replace(repo.marks, status=REMOVED)
    return Marks(ORG, f"repo-{repo.id}", REMOVED)
