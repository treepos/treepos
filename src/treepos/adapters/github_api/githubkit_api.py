"""The client protocol over githubkit: GitHub's REST API, typed, every page of a list read.

`client` and `app_client` build the githubkit clients treepos uses. Each keeps no HTTP cache, since
GitHub marks some answers cacheable for a minute, and apply's re-read before each write must see
GitHub as it is; has a timeout, where githubkit has none; and retries as the run's `Retrying` says
(`retrying.py`), which a run gives every client it builds. An error says whether its request was
tried again on an answer it may already have been carried out on (`ApiError.retried`), and a rate
limit not waited out says when it resets.
"""

import base64
import binascii
import json
from collections.abc import Callable, Mapping
from datetime import UTC, datetime
from typing import Any, Literal, cast
from urllib.parse import quote

import httpx
from cryptography.exceptions import UnsupportedAlgorithm
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from githubkit import AppAuthStrategy, AppInstallationAuthStrategy, GitHub
from githubkit.exception import GitHubException, RateLimitExceeded, RequestFailed
from githubkit.utils import UNSET
from pydantic import ValidationError

from treepos.adapters.github_api.api.account import Account
from treepos.adapters.github_api.api.errors import NOT_FOUND, ApiError
from treepos.adapters.github_api.api.organization import OrgData
from treepos.adapters.github_api.api.people import InvitationData
from treepos.adapters.github_api.api.repos import RepoData
from treepos.adapters.github_api.api.source import FileData
from treepos.adapters.github_api.api.team_members import TeamMemberData
from treepos.adapters.github_api.api.teams import TeamData
from treepos.adapters.github_api.retrying import Retrying, unwrapped
from treepos.github.mark_properties.definitions import Definition
from treepos.github.organization.settings import SETTINGS
from treepos.github.repository.provider import LISTED, PROVIDER
from treepos.github.team.model import PRIVACIES, Privacy

PER_PAGE = 100  # GitHub's largest page, so a list takes the fewest calls


TIMEOUT = httpx.Timeout(30.0, connect=10.0)  # seconds to connect, and to send or read


def client(token: str, *, retrying: Retrying | None = None, **settings: Any) -> GitHub[Any]:
    """githubkit's client for `token`, retrying as `retrying` says, a run's, or a policy of its
    own; `settings` are githubkit's own."""
    return GitHub(token, **_settings(retrying, settings))


def signs(private_key: str) -> bool:
    """Whether `private_key` is an RSA private key, unencrypted, as an App's is, which signs its
    JWTs with RS256. What's wrong with one is never said: it could quote the key."""
    try:
        key = serialization.load_pem_private_key(private_key.encode(), password=None)
    except ValueError, TypeError, UnsupportedAlgorithm:
        return False
    return isinstance(key, rsa.RSAPrivateKey)


def app_client(
    app_id: int,
    private_key: str,
    installation_id: int | None = None,
    *,
    retrying: Retrying | None = None,
    **settings: Any,
) -> GitHub[Any]:
    """githubkit's client for a GitHub App, signing its JWTs with `private_key`: as the App, or as
    its installation `installation_id`, retrying as `client`'s does."""
    auth = (
        AppAuthStrategy(app_id, private_key)
        if installation_id is None
        else AppInstallationAuthStrategy(app_id, private_key, installation_id)
    )
    return GitHub(auth, **_settings(retrying, settings))


def _settings(retrying: Retrying | None, settings: dict[str, Any]) -> dict[str, Any]:
    """Every client's settings, with `settings` over them."""
    given = {"http_cache": False, "auto_retry": retrying or Retrying(), "timeout": TIMEOUT}
    return given | settings


class GithubkitApi:
    def __init__(self, github: GitHub[Any]) -> None:
        self._github = github

    def identity(self) -> Account:
        answer = self._call(lambda: self._github.rest.users.get_authenticated().json())
        account, login = _id(answer), _field(answer, "login")
        if not isinstance(account, int) or not isinstance(login, str):
            raise ApiError("GitHub's answer for the signed-in account names no ID and login")
        return Account(account, login)

    def org_installation(self, org: str) -> int:
        """The ID of the signed-in App's installation on `org`."""
        apps = self._github.rest.apps
        installation = _id(self._call(lambda: apps.get_org_installation(org).json()))
        if not isinstance(installation, int):
            raise ApiError(f"GitHub's answer for the App's installation on {org} names no ID")
        return installation

    def installation_reads(self) -> None:
        """Read as the signed-in installation, which takes its token: a call that fails if it
        can't."""
        apps = self._github.rest.apps
        self._call(lambda: apps.list_repos_accessible_to_installation(per_page=1))

    def org(self, org: str) -> OrgData:
        answer = cast(object, self._call(lambda: self._github.rest.orgs.get(org).json()))
        if not isinstance(answer, dict):
            raise ApiError(f"GitHub's answer for {org} isn't an org")
        found = cast(dict[str, object], answer)
        settings = {k: v for k, v in found.items() if k in SETTINGS}
        plan = found.get("plan")
        if plan is None:  # GitHub shows an org's plan only to an account that may see it
            return OrgData(None, settings)
        name = _field(plan, "name")
        if not isinstance(name, str):
            raise ApiError(f"GitHub's answer for {org} names a plan without its name")
        return OrgData(name, settings)

    def update_org(self, org: str, changes: Mapping[str, object]) -> None:
        body = dict(changes)
        self._send(lambda: self._github.rest.orgs.update(org, data=cast(Any, body)))

    def members(self, org: str, *, role: Literal["admin", "member"]) -> list[int]:
        rest = self._github.rest
        listed = self._call(
            lambda: list(
                rest.paginate(rest.orgs.list_members, org=org, role=role, per_page=PER_PAGE)
            )
        )
        return [user.id for user in listed]

    def invitations(self, org: str) -> list[InvitationData]:
        rest = self._github.rest
        listed = self._call(
            lambda: list(
                rest.paginate(rest.orgs.list_pending_invitations, org=org, per_page=PER_PAGE)
            )
        )
        return [InvitationData(each.login, each.role) for each in listed]

    def account_id(self, login: str) -> int:
        account = _field(
            self._call(lambda: self._github.rest.users.get_by_username(login).json()), "id"
        )
        if not isinstance(account, int):
            raise ApiError(f"GitHub's answer for {login} names no ID")
        return account

    def login(self, account_id: int) -> str:
        login = _field(
            self._call(lambda: self._github.rest.users.get_by_id(account_id).json()), "login"
        )
        if not isinstance(login, str):
            raise ApiError(f"GitHub's answer for account {account_id} names no login")
        return login

    def invite(self, org: str, account_id: int, *, role: Literal["admin", "direct_member"]) -> None:
        orgs = self._github.rest.orgs
        self._call(lambda: orgs.create_invitation(org, invitee_id=account_id, role=role))

    def membership_state(self, org: str, login: str) -> str | None:
        orgs = self._github.rest.orgs
        return self._state(
            f"{login}'s membership of {org}",
            lambda: orgs.get_membership_for_user(org, login).json(),
        )

    def _state(self, what: str, read: Callable[[], object]) -> str | None:
        """A membership's state, or none where GitHub answers there's no such membership."""
        try:
            answer = self._call(read)
        except ApiError as error:
            if error.status == NOT_FOUND:
                return None
            raise
        state = _field(answer, "state")
        if not isinstance(state, str):
            raise ApiError(f"GitHub's answer for {what} names no state")
        return state

    def set_membership(self, org: str, login: str, *, role: Literal["admin", "member"]) -> None:
        orgs = self._github.rest.orgs
        self._call(lambda: orgs.set_membership_for_user(org, login, role=role))

    def remove_membership(self, org: str, login: str) -> None:
        self._call(lambda: self._github.rest.orgs.remove_membership_for_user(org, login))

    def team_members(self, org: str, slug: str) -> list[TeamMemberData]:
        rest = self._github.rest
        listed = self._call(
            lambda: list(
                rest.paginate(
                    rest.teams.list_members_in_org, org=org, team_slug=slug, per_page=PER_PAGE
                )
            )
        )
        return [
            TeamMemberData(
                user.id,
                user.role if isinstance(user.role, str) else None,
                user.inherited if isinstance(user.inherited, bool) else None,
            )
            for user in listed
        ]

    def team_invitations(self, org: str, slug: str) -> list[InvitationData]:
        rest = self._github.rest
        listed = self._call(
            lambda: list(
                rest.paginate(
                    rest.teams.list_pending_invitations_in_org,
                    org=org,
                    team_slug=slug,
                    per_page=PER_PAGE,
                )
            )
        )
        return [InvitationData(each.login, each.role) for each in listed]

    def team_membership_state(self, org: str, slug: str, login: str) -> str | None:
        teams = self._github.rest.teams
        return self._state(
            f"{login}'s membership of {org}'s team {slug}",
            lambda: teams.get_membership_for_user_in_org(org, slug, login).json(),
        )

    def set_team_membership(self, org: str, slug: str, login: str) -> None:
        teams = self._github.rest.teams
        self._call(
            lambda: teams.add_or_update_membership_for_user_in_org(org, slug, login, role="member")
        )

    def remove_team_membership(self, org: str, slug: str, login: str) -> None:
        teams = self._github.rest.teams
        self._call(lambda: teams.remove_membership_for_user_in_org(org, slug, login))

    def repos(self, org: str) -> list[RepoData]:
        rest = self._github.rest
        listed = self._call(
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
        answer, what = self._repo_answer(org, name), f"GitHub's answer for repo {name} in {org}"
        repo_id, named, visibility = answer.get("id"), answer.get("name"), answer.get("visibility")
        topics, archived = _strings(answer.get("topics")), answer.get("archived")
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
        rest = self._github.rest
        values = rest.orgs.custom_properties_for_repos_get_organization_values
        listed = self._call(lambda: list(rest.paginate(values, org=org, per_page=PER_PAGE)))
        return {
            repo.repository_id: {
                each.property_name: each.value if isinstance(each.value, str) else tuple(each.value)
                for each in repo.properties
                if each.value is not None
            }
            for repo in listed
        }

    def create_repo(
        self, org: str, *, name: str, visibility: str, properties: Mapping[str, str]
    ) -> int:
        body: dict[str, Any] = {"name": name, "visibility": visibility}
        if properties:
            body["custom_properties"] = dict(properties)
        made = self._send(lambda: self._github.rest.repos.create_in_org(org, data=cast(Any, body)))
        repo_id = cast(Mapping[str, object], made.json()).get("id")
        if not isinstance(repo_id, int):
            raise ApiError(f"GitHub's answer to making repo {name} in {org} lacks its ID")
        return repo_id

    def update_repo(self, org: str, name: str, changes: Mapping[str, object]) -> None:
        body = dict(changes)
        self._send(lambda: self._github.rest.repos.update(org, name, data=cast(Any, body)))

    def set_topics(self, org: str, name: str, topics: tuple[str, ...]) -> None:
        repos = self._github.rest.repos
        self._call(lambda: repos.replace_all_topics(org, name, names=list(topics)))

    def set_properties(self, org: str, name: str, values: Mapping[str, str]) -> None:
        repos = self._github.rest.repos
        properties: list[Any] = [{"property_name": k, "value": v} for k, v in values.items()]
        self._call(
            lambda: repos.custom_properties_for_repos_create_or_update_repository_values(
                org, name, properties=properties
            )
        )

    def property_definitions(self, org: str) -> list[Definition]:
        orgs = self._github.rest.orgs
        listed = self._call(
            lambda: orgs.custom_properties_for_repos_get_organization_definitions(org).parsed_data
        )
        return [
            Definition(
                name=each.property_name,
                value_type=each.value_type,
                allowed_values=_strings(each.allowed_values),
                values_editable_by=_given(each.values_editable_by, str),
                required=_given(each.required, bool),
                default_value=_given(each.default_value, str),
            )
            for each in listed
        ]

    def define_properties(self, org: str, definitions: tuple[Definition, ...]) -> None:
        orgs = self._github.rest.orgs
        properties: list[Any] = [
            {
                "property_name": d.name,
                "value_type": d.value_type,
                **({} if d.required is None else {"required": d.required}),
                **(
                    {}
                    if d.values_editable_by is None
                    else {"values_editable_by": d.values_editable_by}
                ),
                **({"allowed_values": list(d.allowed_values)} if d.allowed_values else {}),
            }
            for d in definitions
        ]
        self._call(
            lambda: orgs.custom_properties_for_repos_create_or_update_organization_definitions(
                org, properties=properties
            )
        )

    def teams(self, org: str) -> list[TeamData]:
        rest = self._github.rest.teams
        listed = self._call(
            lambda: list(self._github.rest.paginate(rest.list, org=org, per_page=PER_PAGE))
        )
        return [
            TeamData(
                id=team.id,
                name=team.name,
                slug=team.slug,
                privacy=team.privacy if isinstance(team.privacy, str) else "",
                parent=None if team.parent is None else team.parent.name,
                description=team.description,
                notification_setting=(
                    team.notification_setting
                    if isinstance(team.notification_setting, str)
                    else None
                ),
            )
            for team in listed
        ]

    def create_team(
        self,
        org: str,
        *,
        name: str,
        privacy: str,
        parent_id: int | None,
        provider: Mapping[str, object] | None = None,
    ) -> None:
        teams, settings = self._github.rest.teams, dict(provider or {})
        self._send(
            lambda: teams.create(
                org,
                name=name,
                privacy=_privacy(privacy),
                parent_team_id=UNSET if parent_id is None else parent_id,
                description=cast(Any, settings.get("description", UNSET)),
                notification_setting=cast(Any, settings.get("notification_setting", UNSET)),
            )
        )

    def update_team(self, org: str, slug: str, changes: Mapping[str, object]) -> None:
        name, privacy = changes.get("name", UNSET), changes.get("privacy", UNSET)
        parent = changes.get("parent_team_id", UNSET)
        description = changes.get("description", UNSET)
        notification = changes.get("notification_setting", UNSET)
        teams = self._github.rest.teams
        self._send(
            lambda: teams.update_in_org(
                org,
                slug,
                name=UNSET if name is UNSET else str(name),
                privacy=UNSET if privacy is UNSET else _privacy(str(privacy)),
                parent_team_id=UNSET if parent is UNSET else cast(int | None, parent),
                description=cast(Any, description),
                notification_setting=cast(Any, notification),
            )
        )

    def delete_team(self, org: str, slug: str) -> None:
        self._call(lambda: self._github.rest.teams.delete_in_org(org, slug))

    def file(self, owner: str, repo: str, path: str, *, ref: str) -> FileData:
        answer = self._call(
            lambda: self._github.rest.repos.get_content(owner, repo, path, ref=ref).json()
        )
        if isinstance(answer, list):  # a folder's entries
            return FileData("dir", None)
        kind = _field(answer, "type")
        if not isinstance(kind, str):
            raise ApiError(f"GitHub's answer for {owner}/{repo}:{path} names no type")
        if kind != "file":
            return FileData(kind, None)
        content, encoding = _field(answer, "content"), _field(answer, "encoding")
        if encoding != "base64" or not isinstance(content, str):
            return FileData(kind, None)  # over GitHub's 1 MB, which it sends no content for
        try:
            return FileData(kind, base64.b64decode(content))
        except binascii.Error as error:
            raise ApiError(f"GitHub's answer for {owner}/{repo}:{path} isn't base64") from error

    def default_branch(self, owner: str, repo: str) -> str:
        branch = self._repo_answer(owner, repo).get("default_branch")
        if not isinstance(branch, str):
            raise ApiError(f"GitHub's answer for {owner}/{repo} names no default branch")
        return branch

    def branches(self, owner: str, repo: str) -> list[str]:
        rest = self._github.rest
        listed = self._call(
            lambda: list(
                rest.paginate(rest.repos.list_branches, owner=owner, repo=repo, per_page=PER_PAGE)
            )
        )
        return [branch.name for branch in listed]

    def compare(self, owner: str, repo: str, base: str, head: str) -> str:
        # githubkit puts the path in as given, so a branch's `#`, `?` or `%` is escaped here; its
        # `/` stays, as GitHub reads it. One commit a page keeps the answer small.
        basehead = f"{quote(base, safe='/')}...{quote(head, safe='/')}"
        answer = self._call(
            lambda: self._github.rest.repos.compare_commits(
                owner, repo, basehead, per_page=1
            ).json()
        )
        status = _field(answer, "status")
        if not isinstance(status, str):
            raise ApiError(
                f"GitHub's comparison of {base} and {head} in {owner}/{repo} has no status"
            )
        return status

    def _repo_answer(self, owner: str, repo: str) -> dict[str, object]:
        """GitHub's answer for the repo `repo` of `owner`, read by its name."""
        answer = self._call(lambda: self._github.rest.repos.get(owner, repo).json())
        return _object(answer, f"GitHub's answer for {owner}/{repo}")

    def _send[T](self, call: Callable[[], T]) -> T:
        """A write whose body githubkit checks before sending it: a value the body can't hold is an
        `ApiError`, as a refusal of GitHub's own is."""
        try:
            return self._call(call)
        except ValidationError as error:
            first = error.errors()[0]
            raise ApiError(
                f"GitHub's API takes no {first['input']!r} for {first['loc'][0]}"
            ) from error

    def _call[T](self, call: Callable[[], T]) -> T:
        try:
            return call()
        except GitHubException as error:
            raise self._refusal(unwrapped(error)) from error

    def _refusal(self, failure: GitHubException) -> ApiError:
        """`failure` as an `ApiError`: one getting an installation token, as itself."""
        retried = self._retried()
        if isinstance(failure, RateLimitExceeded):
            resets = datetime.now(UTC) + failure.retry_after
            said = _message(failure.response.text)
            return ApiError(
                f"GitHub rate limited it until {resets:%H:%M:%S} UTC: {said}",
                status=failure.response.status_code,
                retried=retried,
            )
        if isinstance(failure, RequestFailed):
            response = failure.response
            return ApiError(
                f"GitHub answered {response.status_code}: {_message(response.text)}",
                status=response.status_code,
                retried=retried,
            )
        return ApiError(f"GitHub's answer never came: {failure}", retried=retried)

    def _retried(self) -> bool:
        """Whether the request that just failed was tried again on an answer it may already have
        been carried out on, as the client's policy recorded it."""
        policy = self._github.config.auto_retry
        return isinstance(policy, Retrying) and policy.retried


def _id(answer: object) -> object:
    """The `id` of a JSON object GitHub answered with, whatever it holds."""
    return _field(answer, "id")


def _object(answer: object, what: str) -> dict[str, object]:
    """`answer`, a JSON object GitHub answered with, or an `ApiError` saying `what` isn't one."""
    if not isinstance(answer, dict):
        raise ApiError(f"{what} isn't an object")
    return cast(dict[str, object], answer)


def _field(answer: object, name: str) -> object:
    """A field of a JSON object GitHub answered with, whatever it holds."""
    return cast(dict[str, object], answer).get(name) if isinstance(answer, dict) else None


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


def _strings(values: object) -> tuple[str, ...] | None:
    if not isinstance(values, list):
        return None
    return tuple(str(each) for each in cast(list[object], values))


def _given[T](value: object, kind: type[T]) -> T | None:
    """`value` where GitHub gave one of `kind`, or none: never a default in its place."""
    return value if isinstance(value, kind) else None


def _privacy(privacy: str) -> Privacy:
    if privacy not in PRIVACIES:
        raise ApiError(f"{privacy!r} isn't a privacy GitHub takes: {', '.join(PRIVACIES)}")
    return privacy


def _message(text: str) -> str:
    """GitHub's own message from an error's body, with each reason its `errors` gives, such as a
    422's, or the body itself."""
    try:
        body = json.loads(text)
    except ValueError:
        return text
    if not isinstance(body, dict):
        return text
    answer = cast(dict[str, object], body)
    reasons = [_reason(each) for each in _listed(answer.get("errors"))]
    message = str(answer.get("message", text))
    return f"{message}: {'; '.join(reasons)}" if reasons else message


def _listed(errors: object) -> list[object]:
    return list(cast(list[object], errors)) if isinstance(errors, list) else []


def _reason(error: object) -> str:
    """One of GitHub's reasons: its message, or else its field and code."""
    if isinstance(error, str):
        return error
    if not isinstance(error, dict):
        return str(error)
    detail = cast(dict[str, object], error)
    if isinstance(message := detail.get("message"), str):
        return message
    return " ".join(str(detail[key]) for key in ("field", "code") if key in detail) or str(detail)
