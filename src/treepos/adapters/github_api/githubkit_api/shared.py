"""What two kinds read, one client's: the org's teams, which teams and team members read; its
members in a role, and an account's ID and login, which org members and team members read; a repo
read by its name, which repos and the source read; and a membership's state, which both memberships
read."""

from collections.abc import Callable
from typing import Literal

from treepos.adapters.github_api.api.errors import NOT_FOUND, ApiError
from treepos.adapters.github_api.api.teams import TeamData
from treepos.adapters.github_api.githubkit_api.answers import field, object_of
from treepos.adapters.github_api.githubkit_api.transport import PER_PAGE, Transport


class SharedClient:
    """GitHub's endpoints two kinds' clients call, which each holds one of."""

    def __init__(self, transport: Transport) -> None:
        self._t = transport

    def teams(self, org: str) -> list[TeamData]:
        rest = self._t.rest.teams
        listed = self._t.call(
            lambda: list(self._t.rest.paginate(rest.list, org=org, per_page=PER_PAGE))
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

    def members(self, org: str, *, role: Literal["admin", "member"]) -> list[int]:
        rest = self._t.rest
        listed = self._t.call(
            lambda: list(
                rest.paginate(rest.orgs.list_members, org=org, role=role, per_page=PER_PAGE)
            )
        )
        return [user.id for user in listed]

    def account_id(self, login: str) -> int:
        account = field(
            self._t.call(lambda: self._t.rest.users.get_by_username(login).json()), "id"
        )
        if not isinstance(account, int):
            raise ApiError(f"GitHub's answer for {login} names no ID")
        return account

    def login(self, account_id: int) -> str:
        login = field(
            self._t.call(lambda: self._t.rest.users.get_by_id(account_id).json()), "login"
        )
        if not isinstance(login, str):
            raise ApiError(f"GitHub's answer for account {account_id} names no login")
        return login

    def repo_answer(self, owner: str, repo: str) -> dict[str, object]:
        """GitHub's answer for the repo `repo` of `owner`, read by its name."""
        answer = self._t.call(lambda: self._t.rest.repos.get(owner, repo).json())
        return object_of(answer, f"GitHub's answer for {owner}/{repo}")

    def membership_state(self, what: str, read: Callable[[], object]) -> str | None:
        """A membership's state, or none where GitHub answers there's no such membership."""
        try:
            answer = self._t.call(read)
        except ApiError as error:
            if error.status == NOT_FOUND:
                return None
            raise
        state = field(answer, "state")
        if not isinstance(state, str):
            raise ApiError(f"GitHub's answer for {what} names no state")
        return state
