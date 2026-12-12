"""An org's repos in the in-memory GitHub, with GitHub's rules for them.

The rules are the repos contract's (tests/contracts/repos.py), which a sandbox run confirmed against
GitHub but for those it marks unverified: a name names one repo, compared ignoring case; a rename
keeps the repo and its ID; an archived repo is read-only, so changing one is refused, though it's
still marked anew; and a repo is marked only with properties the org defines. Archiving marks the
repo with the marks it's given, as treepos's removal does both, and restoring one unarchives it. A
repo the reader isn't told to read in full is read as GitHub's listing of the org's repos shows it,
without the provider settings only the repo read alone holds; an empty description or homepage
reads as GitHub's does. A commit message is set only
with its title. On GitHub Free, turning a wiki or auto-merge on for a repo that isn't public is
taken and ignored.
"""

from collections.abc import Callable, Mapping
from dataclasses import replace
from typing import Any, assert_never

from pydantic import ValidationError

from treepos.adapters.memory_github.store import MemoryGitHub
from treepos.github.repository.address import at, by_address
from treepos.github.repository.limits import PAID_WHEN_PRIVATE, offered
from treepos.github.repository.made import OwnerUnknown, owned
from treepos.github.repository.marks import Marks
from treepos.github.repository.model import Repo
from treepos.github.repository.operations import (
    ArchiveRepo,
    CreateRepo,
    RepoOperation,
    RestoreRepo,
    SetMarks,
    UpdateRepo,
)
from treepos.github.repository.provider import LISTED, PROVIDER, ProviderSettings, as_read
from treepos.github.repository.settings import SETTINGS
from treepos.github.values.marks import PROPERTIES
from treepos.ports.github import ReadError, WriteRefused


class ReposReader:
    """Every repo of the org, by address, read in full where `full` says, as the repos a tree
    manages are.

    The marks are input, and input that can't be read is never read as empty (I6): repos marked
    where the org doesn't define every mark property are a read failure.
    """

    def __init__(self, github: MemoryGitHub, full: Callable[[Repo], bool]) -> None:
        self._github, self._full = github, full

    def read(self, org: str) -> Mapping[str, Repo]:
        repos, defined = self._github.repos(org).values(), self._github.properties(org)
        if any(repo.marks is not None for repo in repos) and not set(PROPERTIES) <= defined:
            raise ReadError("repos are marked, but the org doesn't define every mark property")
        return {at: _as_read(repo, self._full(repo)) for at, repo in by_address(repos).items()}


def _as_read(repo: Repo, full: bool) -> Repo:
    settings = repo.provider.model_dump()
    if not full:
        settings = {name: value for name, value in settings.items() if name in LISTED}
    return replace(repo, provider=as_read(settings))


class ReposWriter:
    def __init__(self, github: MemoryGitHub) -> None:
        self._github = github
        self._made: dict[str, dict[str, int]] = {}  # by org, the ID of each repo made, by address

    def run(self, org: str, operation: RepoOperation) -> None:
        try:
            repos, properties = self._github.repos(org), self._github.properties(org)
        except ReadError as error:
            raise WriteRefused(str(error)) from error
        match operation:
            case CreateRepo(repo=repo):
                _free(repos, repo.name)
                _markable(properties, repo.marks)
                marks = None if repo.marks is None else self._owned(org, repo.marks)
                repo_id = self._github.new_repo_id()
                made = replace(repo, id=repo_id, marks=marks, archived=False)
                repos[repo_id] = _offered(self._github.plan(org), made, ProviderSettings())
                self._made.setdefault(org, {})[at(repo.name)] = repo_id
            case UpdateRepo(name=name, changes=changes):
                repo = _writable(repos, name)
                _changed(repos, repo, changes)
                changed = repos[repo.id or 0]
                repos[repo.id or 0] = _offered(self._github.plan(org), changed, repo.provider)
            case SetMarks(name=name, marks=marks):
                repo = _existing(repos, name)
                _markable(properties, marks)
                repos[repo.id or 0] = replace(repo, marks=self._owned(org, marks))
            case ArchiveRepo(name=name, marks=marks):
                repo = _existing(repos, name)
                _markable(properties, marks)
                repos[repo.id or 0] = replace(repo, archived=True, marks=marks)
            case RestoreRepo(name=name):
                repo = _existing(repos, name)
                repos[repo.id or 0] = replace(repo, archived=False)
            case _:
                assert_never(operation)

    def _owned(self, org: str, marks: Marks) -> Marks:
        try:
            return owned(marks, self._made.get(org, {}))
        except OwnerUnknown as error:
            raise WriteRefused(str(error)) from error


def _existing(repos: Mapping[int, Repo], name: str) -> Repo:
    found = next((r for r in repos.values() if at(r.name) == at(name)), None)
    if found is None:
        raise WriteRefused(f"there's no repo {name}")
    return found


def _writable(repos: Mapping[int, Repo], name: str) -> Repo:
    repo = _existing(repos, name)
    if repo.archived:
        raise WriteRefused(f"repo {name} is archived, so read-only")
    return repo


def _free(repos: Mapping[int, Repo], name: str) -> None:
    if any(at(r.name) == at(name) for r in repos.values()):
        raise WriteRefused(f"a repo is named {name} already")


def _markable(properties: set[str], marks: Marks | None) -> None:
    if marks is not None and not set(PROPERTIES) <= properties:
        raise WriteRefused("the org doesn't define treepos's custom properties")


def _offered(plan: str | None, repo: Repo, before: ProviderSettings) -> Repo:
    """`repo`, as it is once changed, with each setting its org's plan doesn't give it left off
    where it wasn't on `before`: turning one on is taken and ignored, as GitHub does."""
    if offered(plan, repo.visibility):
        return repo
    off = {
        name: False
        for name in PAID_WHEN_PRIVATE
        if getattr(repo.provider, name) is True and getattr(before, name) is not True
    }
    return replace(repo, provider=repo.provider.model_copy(update=off)) if off else repo


def _changed(repos: dict[int, Repo], repo: Repo, changes: Mapping[str, Any]) -> None:
    if unknown := sorted(set(changes) - {*SETTINGS, *PROVIDER}):
        raise WriteRefused(f"a repo's {', '.join(unknown)} can't be changed here")
    name = changes.get("name", repo.name)
    if at(str(name)) != at(repo.name):
        _free(repos, str(name))
    own = {k: v for k, v in changes.items() if k in SETTINGS}
    changed = own | {"topics": tuple(changes.get("topics", repo.topics))}
    settings = repo.provider.model_dump() | {k: v for k, v in changes.items() if k in PROVIDER}
    try:
        provider = type(repo.provider).model_validate(settings)
    except ValidationError as error:
        raise WriteRefused(f"repo {repo.name}: {error.errors()[0]['msg']}") from error
    repos[repo.id or 0] = replace(repo, **changed, provider=provider)
