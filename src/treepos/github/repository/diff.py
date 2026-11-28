"""A repo's diff: from the declared repo and the live one, the operations to make them match.

Pure: it reads nothing and writes nothing. Which live repo a declared one is paired with, by its
marks or a name, is the reconciler's. A live repo paired by its marks under a name the declaration
doesn't list is a replacement: it's removed, as one nobody declares is, and a new one made.
Otherwise the repo is marked as declared, which claims it if it wasn't, unarchived if it's
archived, and then renamed or changed, in that order: a claim sets the marks, then the settings.
"""

from dataclasses import replace

from treepos.github.repository.model import Repo
from treepos.github.repository.operations import (
    CreateRepo,
    RepoOperation,
    RestoreRepo,
    SetMarks,
    UpdateRepo,
)
from treepos.github.repository.removal import marked, retire
from treepos.github.repository.settings import SETTINGS, as_seen


def diff(desired: Repo, live: Repo | None) -> tuple[RepoOperation, ...]:
    made = CreateRepo(replace(desired, previously=(), placing=None, archived=False, id=None))
    if live is None:
        return (made,)
    names = {name.lower() for name in (desired.name, *desired.previously)}
    if live.name.lower() not in names:
        return (*retire(live), made)
    operations: list[RepoOperation] = []
    if desired.marks is not None and live.marks != desired.marks:
        operations.append(SetMarks(live.name, desired.marks, expect=marked(live)))
    if live.archived:
        operations.append(RestoreRepo(live.name, expect={"id": live.id, "archived": True}))
    changes = {f: getattr(desired, f) for f in SETTINGS if getattr(desired, f) != getattr(live, f)}
    if changes:
        operations.append(UpdateRepo(live.name, changes=changes, expect=as_seen(live)))
    return tuple(operations)
