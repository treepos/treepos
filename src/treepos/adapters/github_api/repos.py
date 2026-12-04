"""Repos over GitHub's API: an org's repos and their marks read into the model, placed for the tree
that reads them, and each operation written.

A repo's marks are its values of treepos's custom properties, read for the whole org in one
listing. Its provider settings are those the org's listing holds, and for a repo the tree manages,
the rest too, read from the repo alone: one call each, so a repo the tree doesn't manage costs
none, and one it's claiming has the rest set as declared. A reader and writer that share
`AloneReads` read each repo alone once, until the writer writes it, as apply reads the org before
each operation. A value treepos doesn't know is a
`ReadError`. Marks that are there but can't be read, two repos the tree marks as one,
or repos read for no tree are a `ReadError`, as is a listing that doesn't finish: never fewer
repos or none (I6).

A new repo is made with its marks in the call that makes it, then given its provider settings, then
its topics; an update renames or changes visibility and provider settings in one call, then sets
topics; an archive writes its marks, then archives, since an archived repo is read-only; a restore
unarchives. A repo is briefly busy after a change, and GitHub refuses a write to it meanwhile
(research's 04, "A repo just changed"): a write it answers so, 409 or a 422 saying an operation is
still in progress, is tried again for up to `BUSY_FOR` seconds. A bare 422, as GitHub gives an
archive moments after a create, isn't: no plan archives a repo it made. A write GitHub refuses
otherwise, or whose answer never came, is a `WriteRefused` naming the repo at once; the next plan
reads what's there.
"""

import time
from collections.abc import Callable, Mapping
from dataclasses import replace
from typing import assert_never, cast, get_args

from pydantic import ValidationError

from treepos.adapters.github_api.api import ApiError, RepoData, ReposApi
from treepos.github.repository.marks import PROPERTIES, Marks, UnreadableMarks, marks_of
from treepos.github.repository.model import Placing, Repo, Visibility
from treepos.github.repository.operations import (
    ArchiveRepo,
    CreateRepo,
    RepoOperation,
    RestoreRepo,
    SetMarks,
    UpdateRepo,
)
from treepos.github.repository.placed import Unplaceable, placed
from treepos.github.repository.provider import PROVIDER, ProviderSettings, as_read
from treepos.ports.github import ReadError, WriteRefused

_VISIBILITIES: dict[str, Visibility] = {v: v for v in get_args(Visibility.__value__)}


class AloneReads:
    """Each repo's settings read alone, kept until a write to it: one read per repo per run."""

    def __init__(self) -> None:
        self._read: dict[tuple[str, str], dict[str, object]] = {}

    def get(self, api: ReposApi, org: str, name: str) -> dict[str, object]:
        key = (org, name.lower())
        if key not in self._read:
            self._read[key] = api.repo_settings(org, name)
        return self._read[key]

    def forget(self, org: str, name: str) -> None:
        self._read.pop((org, name.lower()), None)


class ReposReader:
    def __init__(self, api: ReposApi, placing: Placing, alone: AloneReads | None = None) -> None:
        self._api, self._placing = api, placing
        self._alone = AloneReads() if alone is None else alone

    def read(self, org: str) -> Mapping[str, Repo]:
        try:
            listed, values = self._api.repos(org), self._api.property_values(org)
        except ApiError as error:
            raise ReadError(f"{org}'s repos can't be read: {error}") from error
        repos = [_repo(org, each, values.get(each.id, {})) for each in listed]
        try:
            read = placed(repos, self._placing)
        except Unplaceable as error:
            raise ReadError(str(error)) from error
        return {address: self._settled(org, repo) for address, repo in read.items()}

    def _settled(self, org: str, repo: Repo) -> Repo:
        """`repo` with the provider settings only reading it alone holds, if the tree manages it."""
        marks = repo.marks
        if marks is None or marks.tree != self._placing.tree or marks.status != "managed":
            return repo
        try:
            alone = self._alone.get(self._api, org, repo.name)
        except ApiError as error:
            raise ReadError(f"{org}'s repo {repo.name} can't be read: {error}") from error
        listed = repo.provider.model_dump(exclude_none=True)
        return replace(repo, provider=_provider(org, repo.name, listed | alone))


def _repo(org: str, data: RepoData, values: Mapping[str, str | tuple[str, ...]]) -> Repo:
    visibility = _VISIBILITIES.get(data.visibility)
    if visibility is None:
        raise ReadError(f"{org}'s repo {data.name} has a visibility treepos doesn't know")
    marked = {k: v for k, v in values.items() if k in PROPERTIES}
    if lists := sorted(k for k, v in marked.items() if not isinstance(v, str)):
        problem = f"{', '.join(lists)} hold several values"
        raise ReadError(f"{org}'s repo {data.name}'s marks can't be read: {problem}")
    try:
        marks = marks_of({k: v for k, v in marked.items() if isinstance(v, str)})
    except UnreadableMarks as error:
        raise ReadError(f"{org}'s repo {data.name}'s marks can't be read: {error}") from error
    provider = _provider(org, data.name, data.settings)
    return Repo(
        data.name, visibility, data.topics, data.archived, data.id, marks, provider=provider
    )


def _provider(org: str, name: str, settings: Mapping[str, object]) -> ProviderSettings:
    try:
        return as_read(settings)
    except ValidationError as error:
        problem = "; ".join(
            f"{e['loc'][0] if e['loc'] else ''}: {e['msg']}" for e in error.errors()
        )
        raise ReadError(
            f"{org}'s repo {name} has a setting treepos can't read: {problem}"
        ) from error


BUSY_FOR = 30  # seconds a busy repo is waited for, which the sandbox saw clear within
_RETRY_AFTER = 2  # seconds between tries


class ReposWriter:
    def __init__(
        self,
        api: ReposApi,
        *,
        wait: Callable[[float], None] = time.sleep,
        clock: Callable[[], float] = time.monotonic,
        alone: AloneReads | None = None,
    ) -> None:
        self._api, self._wait, self._clock = api, wait, clock
        self._alone = AloneReads() if alone is None else alone

    def run(self, org: str, operation: RepoOperation) -> None:
        api = self._api
        match operation:
            case CreateRepo(repo=repo):
                values = {} if repo.marks is None else repo.marks.values()
                self._write(
                    org,
                    repo.name,
                    lambda: api.create_repo(
                        org, name=repo.name, visibility=repo.visibility, properties=values
                    ),
                )
                if settings := repo.provider.model_dump(exclude_none=True):
                    self._write(org, repo.name, lambda: api.update_repo(org, repo.name, settings))
                if repo.topics:
                    self._write(org, repo.name, lambda: api.set_topics(org, repo.name, repo.topics))
            case UpdateRepo(name=name, changes=changes):
                body = {k: v for k, v in changes.items() if k in ("name", "visibility", *PROVIDER)}
                if body:
                    self._write(org, name, lambda: api.update_repo(org, name, body))
                if "topics" in changes:
                    now = str(body.get("name", name))
                    topics = tuple(str(t) for t in _topics(changes["topics"]))
                    self._write(org, now, lambda: api.set_topics(org, now, topics))
            case SetMarks(name=name, marks=marks):
                self._mark(org, name, marks)
            case ArchiveRepo(name=name, marks=marks):
                self._mark(org, name, marks)
                self._write(org, name, lambda: api.update_repo(org, name, {"archived": True}))
            case RestoreRepo(name=name):
                self._write(org, name, lambda: api.update_repo(org, name, {"archived": False}))
            case _:
                assert_never(operation)

    def _mark(self, org: str, name: str, marks: Marks) -> None:
        self._write(org, name, lambda: self._api.set_properties(org, name, marks.values()))

    def _write(self, org: str, name: str, write: Callable[[], None]) -> None:
        self._alone.forget(org, name)
        deadline = self._clock() + BUSY_FOR
        while True:
            try:
                write()
                return
            except ApiError as error:
                if not _busy(error) or self._clock() >= deadline:
                    raise WriteRefused(f"repo {name} in {org}: {error}") from error
            self._wait(_RETRY_AFTER)


def _busy(error: ApiError) -> bool:
    """Whether GitHub refused a write only because the repo is still changing."""
    return error.status == 409 or (error.status == 422 and "still in progress" in str(error))


def _topics(value: object) -> tuple[object, ...]:
    if not isinstance(value, tuple | list):
        raise WriteRefused(f"a repo's topics are a list, not {value!r}")
    return tuple(cast("list[object] | tuple[object, ...]", value))
