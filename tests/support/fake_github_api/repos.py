"""The fake of GitHub's repos endpoints, over the in-memory GitHub's repos writer.

It owns the org's repo listing as GitHub shows it: only the settings GitHub's listing holds
(`LISTED`, the rest are read from the repo alone), an empty description or homepage as null, and a
custom property's value only for a property the org defines, since GitHub holds no value of one it
doesn't. A repo read by its name gives every setting, and its custom property values beside them.

What GitHub holds of a repo that the in-memory GitHub can't, a test says: `lists_repo_as` and
`values_of`.
"""

from collections.abc import Mapping
from dataclasses import replace
from typing import Any, cast

from tests.support.api_errors import not_found, unprocessable
from tests.support.fake_github_api.shared import SharedFake
from treepos.adapters.github_api.api.repos import RepoData
from treepos.adapters.memory_github.repos import ReposWriter
from treepos.github.repository.address import at
from treepos.github.repository.marks import Marks, UnreadableMarks, marks_of
from treepos.github.repository.model import Repo, Visibility
from treepos.github.repository.operations import (
    ArchiveRepo,
    CreateRepo,
    RestoreRepo,
    SetMarks,
    UpdateRepo,
)
from treepos.github.repository.provider import LISTED, TEXT


class FakeReposApi:
    def __init__(self, shared: SharedFake) -> None:
        self.shared = shared
        self._repo_as = dict[tuple[str, str], dict[str, Any]]()
        self._values = dict[tuple[str, int], dict[str, str | tuple[str, ...]]]()

    def lists_repo_as(self, org: str, name: str, **fields: Any) -> None:
        """GitHub gives the repo `name` with these `RepoData` fields instead, listed or read by
        its name."""
        self._repo_as.setdefault((org, at(name)), {}).update(fields)

    def values_of(self, org: str, repo: str, values: Mapping[str, str | tuple[str, ...]]) -> None:
        """GitHub holds exactly these custom property values for the repo, its marks or not."""
        found = next(r for r in self.shared.github.repos(org).values() if r.name == repo)
        assert found.id is not None
        self._values[(org, found.id)] = dict(values)

    def repos(self, org: str) -> list[RepoData]:
        self.shared.call("repos", org)
        self.shared.known(org)
        return [self._listed(org, repo) for repo in self.shared.github.repos(org).values()]

    def property_values(self, org: str) -> dict[int, dict[str, str | tuple[str, ...]]]:
        self.shared.call("property_values", org)
        self.shared.known(org)
        repos = self.shared.github.repos(org).values()
        held = {repo.id: self._held(org, repo) for repo in repos if repo.id is not None}
        return {repo_id: values for repo_id, values in held.items() if values is not None}

    def repo(self, org: str, name: str) -> RepoData:
        self.shared.call("repo", org, name)
        repo = self._repo(org, name)
        listed = self._listed(org, repo)
        rest = repo.provider.model_dump(exclude_none=True)
        settings = {**listed.settings, **{k: v for k, v in rest.items() if k not in LISTED}}
        read = replace(listed, settings=settings, properties=self._held(org, repo) or {})
        return replace(read, **self._repo_as.get((org, at(repo.name)), {}))

    def create_repo(
        self, org: str, *, name: str, visibility: str, properties: Mapping[str, str]
    ) -> int:
        self.shared.call_writing("create_repo", org, name, visibility, dict(properties))
        self.shared.known(org)
        repo = Repo(name, cast("Visibility", visibility), marks=self._marks(properties))
        self.shared.write(lambda: ReposWriter(self.shared.github).run(org, CreateRepo(repo)))
        return self._repo(org, name).id or 0

    def update_repo(self, org: str, name: str, changes: Mapping[str, object]) -> None:
        self.shared.call_writing("update_repo", org, name, dict(changes))
        self._repo(org, name)
        rest = {k: v for k, v in changes.items() if k != "archived"}
        if rest:
            update = UpdateRepo(name, changes=rest, expect={})
            self.shared.write(lambda: ReposWriter(self.shared.github).run(org, update))
        if "archived" in changes:
            now = self._repo(org, str(rest.get("name", name)))
            if changes["archived"]:
                # GitHub's call changes no property, so the in-memory GitHub archives the repo
                # with the marks it has, or none where it has none
                archive = ArchiveRepo(now.name, cast("Marks", now.marks), expect={})
                self.shared.write(lambda: ReposWriter(self.shared.github).run(org, archive))
            else:
                restore = RestoreRepo(now.name, expect={})
                self.shared.write(lambda: ReposWriter(self.shared.github).run(org, restore))

    def set_topics(self, org: str, name: str, topics: tuple[str, ...]) -> None:
        self.shared.call_writing("set_topics", org, name, topics)
        self._repo(org, name)
        update = UpdateRepo(name, changes={"topics": topics}, expect={})
        self.shared.write(lambda: ReposWriter(self.shared.github).run(org, update))

    def set_properties(self, org: str, name: str, values: Mapping[str, str]) -> None:
        self.shared.call_writing("set_properties", org, name, dict(values))
        repo = self._repo(org, name)
        marks = self._marks(values)
        if marks is not None:
            self._values.pop((org, repo.id or 0), None)
            set_marks = SetMarks(name, marks, expect={})
            self.shared.write(lambda: ReposWriter(self.shared.github).run(org, set_marks))

    def _held(self, org: str, repo: Repo) -> dict[str, str | tuple[str, ...]] | None:
        """`repo`'s custom property values, none where it holds none."""
        assert repo.id is not None
        if (org, repo.id) in self._values:
            return self._values[(org, repo.id)]
        if repo.marks is None:
            return None
        # GitHub holds no value of a property not defined
        defined = self.shared.github.properties(org)
        return {k: v for k, v in repo.marks.values().items() if k in defined}

    def _repo(self, org: str, name: str) -> Repo:
        self.shared.known(org)
        for repo in self.shared.github.repos(org).values():
            if at(repo.name) == at(name):
                return repo
        raise not_found()

    def _marks(self, values: Mapping[str, str]) -> Marks | None:
        try:
            return marks_of(values) if values else None
        except UnreadableMarks as unreadable:
            raise unprocessable(str(unreadable)) from unreadable

    def _listed(self, org: str, repo: Repo) -> RepoData:
        provider = repo.provider.model_dump()
        settings = {name: provider[name] for name in LISTED if provider[name] is not None}
        settings |= {name: settings.get(name) or None for name in TEXT}
        data = RepoData(
            repo.id or 0, repo.name, repo.visibility, repo.topics, repo.archived, settings
        )
        return replace(data, **self._repo_as.get((org, at(repo.name)), {}))
