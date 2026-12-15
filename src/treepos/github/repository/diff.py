"""A repo's diff: from the declared repo and the live one, the operations to make them match.

Pure: it reads nothing and writes nothing. Which live repo a declared one is paired with, by its
name or a former one, is the reconciler's. The repo is marked as declared, which claims it if it
wasn't, unarchived if it's archived, and then renamed or changed, in that order: a claim sets the
marks, then the settings.
A provider setting is changed only where it's declared and differs from what was read, and a
commit message with its title, as GitHub takes them; the change expects each value read, if one was.
"""

from dataclasses import replace

from treepos.github.repository.model import Repo
from treepos.github.repository.operations import (
    CreateRepo,
    RepoOperation,
    RestoreRepo,
    SetProperties,
    UpdateRepo,
)
from treepos.github.repository.property_values import values_of
from treepos.github.repository.provider import PAIRED, PROVIDER
from treepos.github.repository.removal import marked
from treepos.github.repository.seen import as_seen
from treepos.github.repository.settings import SETTINGS, value


def diff(desired: Repo, live: Repo | None) -> tuple[RepoOperation, ...]:
    if live is None:
        made = replace(desired, marks=None, archived=False, id=None)
        return (CreateRepo(made, values_of(desired.marks)),)
    operations: list[RepoOperation] = []
    if desired.marks is not None and live.marks != desired.marks:
        operations.append(SetProperties(live.name, values_of(desired.marks), expect=marked(live)))
    if live.archived:
        operations.append(RestoreRepo(live.name, expect={"id": live.id, "archived": True}))
    changes = {f: getattr(desired, f) for f in SETTINGS if getattr(desired, f) != getattr(live, f)}
    provider = {
        f: wanted
        for f in PROVIDER
        if (wanted := value(desired, f)) is not None and wanted != value(live, f)
    }
    for message, title in PAIRED:
        if message in provider:
            provider[title] = value(desired, title)
    read = {f: value(live, f) for f in provider if value(live, f) is not None}
    if changes or provider:
        expect = as_seen(live) | read
        operations.append(UpdateRepo(live.name, changes=changes | provider, expect=expect))
    return tuple(operations)
