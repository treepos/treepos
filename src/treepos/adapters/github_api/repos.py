"""Repos over GitHub's API: an org's repos and their custom property values read into the model, and
each operation written.

A repo's property values are read as they are, for the whole org in one listing. Its provider
settings are those the org's listing holds, and for a repo the reader is told to read in full, the
rest too, read from the repo alone: one call each, so a repo it isn't told to read in full costs
none. A reader and writer that share `AloneReads` read each repo alone once, until the writer writes
it, as apply reads the org before each operation; it keeps the org's list of repos and its plan
too, for the readers of what's in the repos. A value treepos doesn't know is a `ReadError`, as
is a listing that doesn't finish: never fewer repos or none (I6).

A new repo is made with its property values in the call that makes it, whose answer holds the ID
that the values of those it owns name it by: GitHub can list a repo some time after it's made. It's
then given its provider settings, then its topics; an update renames or changes visibility and
provider settings in one call, then sets topics; an archive writes its property values, then
archives, since an archived repo is read-only; a restore unarchives. The client's retry policy waits
out a repo GitHub says is still changing (`retrying.py`). A write is made as `writing.py` says, a
refusal naming the repo; a rename is read back by the repo's new name in the org's list, since
GitHub takes a name in any case, and a create by reading the repo alone, not from the listing, for
the values it was made with and its ID; never one made with none, which can't be told from
anyone's."""

from collections.abc import Callable, Mapping
from dataclasses import replace
from typing import assert_never, cast, get_args

from pydantic import ValidationError

from treepos.adapters.github_api.api.errors import ApiError
from treepos.adapters.github_api.api.repos import RepoData, ReposApi
from treepos.adapters.github_api.api.rulesets import RulesetData
from treepos.adapters.github_api.writing import Done, write
from treepos.github.repository.address import at, by_address
from treepos.github.repository.model import Repo, Visibility
from treepos.github.repository.operations import (
    ArchiveRepo,
    CreateRepo,
    RepoOperation,
    RestoreRepo,
    SetProperties,
    UpdateRepo,
)
from treepos.github.repository.provider import PROVIDER, ProviderSettings, as_read
from treepos.github.repository.repo_id import UnmadeRepo, Values, resolved
from treepos.ports.github import ReadError, WriteRefused

_VISIBILITIES: dict[str, Visibility] = {v: v for v in get_args(Visibility.__value__)}


class AloneReads:
    """What a run reads of GitHub more than once, read once and kept until a write changes it: each
    repo read alone, and its rulesets, until a write to the repo; the org's list of repos, for the
    readers of what's in them, until a write to any repo; and the org's plan, which no run
    changes."""

    def __init__(self) -> None:
        self._read: dict[tuple[str, str], RepoData] = {}
        self._rulesets: dict[tuple[str, str], list[RulesetData]] = {}
        self._listed: dict[str, Mapping[str, Repo]] = {}
        self._plans: dict[str, str | None] = {}

    def get(self, api: ReposApi, org: str, name: str) -> RepoData:
        key = (org, at(name))
        if key not in self._read:
            self._read[key] = api.repo(org, name)
        return self._read[key]

    def rulesets(
        self, read: Callable[[], list[RulesetData]], org: str, name: str
    ) -> list[RulesetData]:
        """The repo's rulesets, as `read` reads them, once until a write to the repo."""
        key = (org, at(name))
        if key not in self._rulesets:
            self._rulesets[key] = read()
        return self._rulesets[key]

    def listed(self, read: Callable[[str], Mapping[str, Repo]], org: str) -> Mapping[str, Repo]:
        """The org's repos, as `read` reads them, once until a write to any of them."""
        if org not in self._listed:
            self._listed[org] = read(org)
        return self._listed[org]

    def plan(self, read: Callable[[str], str | None], org: str) -> str | None:
        """The org's plan, as `read` reads it, once for all who share this, as a run's do."""
        if org not in self._plans:
            self._plans[org] = read(org)
        return self._plans[org]

    def forget(self, org: str, name: str) -> None:
        """All that's kept of the repo, and the org's list of repos, as a write to the repo can
        change its name, visibility or marks there."""
        self._read.pop((org, at(name)), None)
        self.forget_rulesets(org, name)
        self._listed.pop(org, None)

    def forget_rulesets(self, org: str, name: str) -> None:
        self._rulesets.pop((org, at(name)), None)


class ReposReader:
    """Every repo of the org, by address, read in full where `full` says, as the repos a tree
    manages are."""

    def __init__(
        self, api: ReposApi, full: Callable[[Repo], bool], alone: AloneReads | None = None
    ) -> None:
        self._api, self._full = api, full
        self._alone = AloneReads() if alone is None else alone

    def read(self, org: str) -> Mapping[str, Repo]:
        try:
            listed, values = self._api.repos(org), self._api.property_values(org)
        except ApiError as error:
            raise ReadError(f"{org}'s repos can't be read: {error}") from error
        repos = [_repo(org, each, values.get(each.id, {})) for each in listed]
        read = by_address(repos)
        return {address: self._settled(org, repo) for address, repo in read.items()}

    def _settled(self, org: str, repo: Repo) -> Repo:
        """`repo`, if it's read in full, with every provider setting reading it alone gives over
        those its listing gave."""
        if not self._full(repo):
            return repo
        try:
            alone = self._alone.get(self._api, org, repo.name)
        except ApiError as error:
            raise ReadError(f"{org}'s repo {repo.name} can't be read: {error}") from error
        listed = repo.provider.model_dump(exclude_none=True)
        return replace(repo, provider=_provider(org, repo.name, listed | dict(alone.settings)))


def _repo(org: str, data: RepoData, values: Mapping[str, str | tuple[str, ...]]) -> Repo:
    visibility = _VISIBILITIES.get(data.visibility)
    if visibility is None:
        raise ReadError(f"{org}'s repo {data.name} has a visibility treepos doesn't know")
    provider = _provider(org, data.name, data.settings)
    return Repo(
        data.name,
        visibility,
        data.topics,
        data.archived,
        data.id,
        properties=dict(values),
        provider=provider,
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


class ReposWriter:
    def __init__(self, api: ReposApi, *, alone: AloneReads | None = None) -> None:
        self._api = api
        self._alone = AloneReads() if alone is None else alone
        self._made: dict[str, dict[str, int]] = {}  # by org, the ID of each repo made, by address

    def run(self, org: str, operation: RepoOperation) -> None:
        api = self._api
        match operation:
            case CreateRepo(repo=repo, properties=properties):
                values = self._resolved(org, properties)
                made: Done = lambda _: self._found(org, repo.name, values)  # noqa: E731
                self._write(org, repo.name, lambda: self._create(org, repo, values), done=made)
                if settings := repo.provider.model_dump(exclude_none=True):
                    self._write(org, repo.name, lambda: api.update_repo(org, repo.name, settings))
                if repo.topics:
                    self._write(org, repo.name, lambda: api.set_topics(org, repo.name, repo.topics))
            case UpdateRepo(name=name, changes=changes):
                body = {k: v for k, v in changes.items() if k in ("name", "visibility", *PROVIDER)}
                renamed = str(body.get("name", name))
                done: Done | None = (lambda _: self._has(org, renamed)) if renamed != name else None
                if body:
                    self._write(org, name, lambda: api.update_repo(org, name, body), done=done)
                if "topics" in changes:
                    now = str(body.get("name", name))
                    topics = tuple(cast("tuple[str, ...]", changes["topics"]))
                    self._write(org, now, lambda: api.set_topics(org, now, topics))
            case SetProperties(name=name, properties=properties):
                self._set(org, name, properties)
            case ArchiveRepo(name=name, properties=properties):
                self._set(org, name, properties)
                self._write(org, name, lambda: api.update_repo(org, name, {"archived": True}))
            case RestoreRepo(name=name):
                self._write(org, name, lambda: api.update_repo(org, name, {"archived": False}))
            case _:
                assert_never(operation)

    def _create(self, org: str, repo: Repo, values: Mapping[str, str]) -> None:
        made = self._api.create_repo(
            org, name=repo.name, visibility=repo.visibility, properties=values
        )
        self._note(org, repo.name, made)

    def _found(self, org: str, name: str, sent: Mapping[str, str]) -> bool:
        """Whether the repo `name` reads back with the values `sent`, so it's the one a create of
        it with them made, whose ID is then noted as made: never one made with none, which can't
        be told from anyone's."""
        if not sent:
            return False
        try:
            there = self._api.repo(org, name)
        except ApiError:
            return False
        held = there.properties
        if held is None or {k: held.get(k) for k in sent} != sent:
            return False
        self._note(org, name, there.id)
        return True

    def _note(self, org: str, name: str, repo_id: int) -> None:
        """Note that this made repo `name`, which GitHub gave the ID `repo_id`."""
        self._made.setdefault(org, {})[at(name)] = repo_id

    def _resolved(self, org: str, properties: Values) -> dict[str, str]:
        try:
            return resolved(properties, self._made.get(org, {}))
        except UnmadeRepo as error:
            raise WriteRefused(str(error)) from error

    def _set(self, org: str, name: str, properties: Values) -> None:
        values = self._resolved(org, properties)
        self._write(org, name, lambda: self._api.set_properties(org, name, values))

    def _write(
        self,
        org: str,
        name: str,
        call: Callable[[], None],
        *,
        done: Done | None = None,
    ) -> None:
        self._alone.forget(org, name)
        write(f"repo {name} in {org}", call, done=done)

    def _has(self, org: str, name: str) -> bool:
        """Whether GitHub lists a repo named `name`, exactly: it takes a name in any case."""
        try:
            return any(repo.name == name for repo in self._api.repos(org))
        except ApiError:
            return False
