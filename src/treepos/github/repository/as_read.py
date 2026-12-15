"""A live repo as the model has it: its marks read from the custom property values its adapter
read, as GitHub shows them, and whether it's managed, as they say. Marks that are there but can't
be read are an `Unreadable`, never read as none (I6)."""

from dataclasses import replace

from treepos.framework.object_type import Unreadable
from treepos.framework.run import Run
from treepos.github.repository.marks import UnreadableMarks, marks_of
from treepos.github.repository.model import Repo
from treepos.github.values.marks import MANAGED


def as_read(repo: Repo) -> Repo:
    """`repo`, with the marks its property values hold."""
    try:
        return replace(repo, marks=marks_of(repo.properties))
    except UnreadableMarks as error:
        raise Unreadable(f"repo {repo.name}'s marks can't be read: {error}") from error


def managed(repo: Repo, run: Run) -> bool:
    """Whether a live repo is managed, as its marks say."""
    return repo.marks is not None and repo.marks.status == MANAGED
