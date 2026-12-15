"""The org's repos, listed, read and changed: the repos protocol over githubkit."""

from collections.abc import Mapping
from typing import Any, cast

from githubkit.utils import UNSET

from treepos.adapters.github_api.api.errors import ApiError
from treepos.adapters.github_api.api.repos import RepoData
from treepos.adapters.github_api.githubkit_api.answers import strings
from treepos.adapters.github_api.githubkit_api.shared import SharedClient
from treepos.adapters.github_api.githubkit_api.transport import PER_PAGE, Transport
from treepos.github.repository.model import Visibility
from treepos.github.repository.provider import LISTED, PROVIDER


class ReposClient:
    """Fills `ReposApi`."""

    def __init__(self, transport: Transport) -> None:
        self._t, self._shared = transport, SharedClient(transport)

    def repos(self, org: str) -> list[RepoData]:
        rest = self._t.rest
        listed = self._t.call(
            lambda: list(
                rest.paginate(rest.repos.list_for_org, org=org, type="all", per_page=PER_PAGE)
            )
        )
        found: list[RepoData] = []
        for repo in listed:
            visibility, topics, archived = repo.visibility, repo.topics, repo.archived
            if not (isinstance(visibility, str) and isinstance(archived, bool)):
                raise ApiError(f"GitHub's listing of repo {repo.name} in {org} lacks a setting")
            if not isinstance(topics, list):
                raise ApiError(f"GitHub's listing of repo {repo.name} in {org} lacks its topics")
            settings = {
                name: value for name in LISTED if (value := getattr(repo, name, None)) is not UNSET
            }
            found.append(
                RepoData(repo.id, repo.name, visibility, tuple(topics), archived, settings)
            )
        return found

    def repo(self, org: str, name: str) -> RepoData:
        answer, what = (
            self._shared.repo_answer(org, name),
            f"GitHub's answer for repo {name} in {org}",
        )
        repo_id, named, visibility = answer.get("id"), answer.get("name"), answer.get("visibility")
        topics, archived = strings(answer.get("topics")), answer.get("archived")
        held = answer.get("custom_properties")
        if not (
            isinstance(repo_id, int)
            and isinstance(named, str)
            and isinstance(visibility, str)
            and isinstance(archived, bool)
            and topics is not None
        ):
            raise ApiError(f"{what} lacks its ID, name, visibility, topics or archived")
        settings = {k: answer[k] for k in PROVIDER if k in answer}
        given = cast(dict[str, object], held) if isinstance(held, dict) else None
        properties = None if given is None else _properties(given, what)
        return RepoData(repo_id, named, visibility, topics, archived, settings, properties)

    def property_values(self, org: str) -> dict[int, dict[str, str | tuple[str, ...]]]:
        rest = self._t.rest
        values = rest.orgs.custom_properties_for_repos_get_organization_values
        listed = self._t.call(lambda: list(rest.paginate(values, org=org, per_page=PER_PAGE)))
        return {
            repo.repository_id: {
                each.property_name: each.value if isinstance(each.value, str) else tuple(each.value)
                for each in repo.properties
                if each.value is not None
            }
            for repo in listed
        }

    def create_repo(
        self, org: str, *, name: str, visibility: Visibility, properties: Mapping[str, str]
    ) -> int:
        body: dict[str, Any] = {"name": name, "visibility": visibility}
        if properties:
            body["custom_properties"] = dict(properties)
        made = self._t.send(lambda: self._t.rest.repos.create_in_org(org, data=cast(Any, body)))
        repo_id = cast(Mapping[str, object], made.json()).get("id")
        if not isinstance(repo_id, int):
            raise ApiError(f"GitHub's answer to making repo {name} in {org} lacks its ID")
        return repo_id

    def update_repo(self, org: str, name: str, changes: Mapping[str, object]) -> None:
        body = dict(changes)
        self._t.send(lambda: self._t.rest.repos.update(org, name, data=cast(Any, body)))

    def set_topics(self, org: str, name: str, topics: tuple[str, ...]) -> None:
        repos = self._t.rest.repos
        self._t.call(lambda: repos.replace_all_topics(org, name, names=list(topics)))

    def set_properties(self, org: str, name: str, values: Mapping[str, str]) -> None:
        repos = self._t.rest.repos
        properties: list[Any] = [{"property_name": k, "value": v} for k, v in values.items()]
        self._t.call(
            lambda: repos.custom_properties_for_repos_create_or_update_repository_values(
                org, name, properties=properties
            )
        )


def _properties(held: dict[str, object], what: str) -> dict[str, str | tuple[str, ...]]:
    """A repo's custom property values, as `what`, GitHub's answer, holds them: a multi-select's as
    a tuple, one with no value left out, and one of no other shape an `ApiError`."""
    values: dict[str, str | tuple[str, ...]] = {}
    for key, value in held.items():
        each = cast(list[object], value) if isinstance(value, list) else None
        if isinstance(value, str):
            values[key] = value
        elif each is not None and all(isinstance(one, str) for one in each):
            values[key] = tuple(str(one) for one in each)
        elif value is not None:
            raise ApiError(f"{what} has an odd {key}")
    return values
