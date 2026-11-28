"""Repos over GitHub's API: an org's repos and their marks read into the model, placed for the tree
that reads them, and each operation written.

A repo's marks are its values of treepos's custom properties, read for the whole org in one
listing. Marks that are there but can't be read, two repos the tree marks as one, or repos read for
no tree are a `ReadError`, as is a listing that doesn't finish: never fewer repos or none (I6).

A new repo is made with its marks in the call that makes it, and its topics set after; an update
renames or changes visibility, then sets topics; an archive writes its marks, then archives, since
an archived repo is read-only; a restore unarchives. A write GitHub refuses, or whose answer never
came, is a `WriteRefused` naming the repo; the next plan reads what's there.
"""

from collections.abc import Callable, Mapping
from typing import assert_never, cast, get_args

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
from treepos.ports.github import ReadError, WriteRefused

_VISIBILITIES: dict[str, Visibility] = {v: v for v in get_args(Visibility.__value__)}


class ReposReader:
    def __init__(self, api: ReposApi, placing: Placing | None) -> None:
        self._api, self._placing = api, placing

    def read(self, org: str) -> Mapping[str, Repo]:
        try:
            listed, values = self._api.repos(org), self._api.property_values(org)
        except ApiError as error:
            raise ReadError(f"{org}'s repos can't be read: {error}") from error
        repos = [_repo(org, each, values.get(each.id, {})) for each in listed]
        try:
            return placed(repos, self._placing)
        except Unplaceable as error:
            hint = (
                "" if self._placing else ": pass --runner-repo-id or --runner-repo"
            )  # as a run does
            raise ReadError(f"{error}{hint}") from error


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
    return Repo(data.name, visibility, data.topics, data.archived, data.id, marks)


class ReposWriter:
    def __init__(self, api: ReposApi) -> None:
        self._api = api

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
                if repo.topics:
                    self._write(org, repo.name, lambda: api.set_topics(org, repo.name, repo.topics))
            case UpdateRepo(name=name, changes=changes):
                body = {k: v for k, v in changes.items() if k in ("name", "visibility")}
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
        try:
            write()
        except ApiError as error:
            raise WriteRefused(f"repo {name} in {org}: {error}") from error


def _topics(value: object) -> tuple[object, ...]:
    if not isinstance(value, tuple | list):
        raise WriteRefused(f"a repo's topics are a list, not {value!r}")
    return tuple(cast("list[object] | tuple[object, ...]", value))
