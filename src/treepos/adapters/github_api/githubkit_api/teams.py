"""The org's teams, listed and changed: the teams protocol over githubkit."""

from collections.abc import Mapping
from typing import Any, cast

from githubkit.utils import UNSET

from treepos.adapters.github_api.api.errors import ApiError
from treepos.adapters.github_api.api.teams import TeamData
from treepos.adapters.github_api.githubkit_api.shared import SharedClient
from treepos.adapters.github_api.githubkit_api.transport import Transport
from treepos.github.team.model import PRIVACIES, Privacy


class TeamsClient:
    """Fills `TeamsApi`."""

    def __init__(self, transport: Transport) -> None:
        self._t, self._shared = transport, SharedClient(transport)

    def teams(self, org: str) -> list[TeamData]:
        return self._shared.teams(org)

    def create_team(
        self,
        org: str,
        *,
        name: str,
        privacy: str,
        parent_id: int | None,
        provider: Mapping[str, object] | None = None,
    ) -> None:
        teams, settings = self._t.rest.teams, dict(provider or {})
        self._t.send(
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
        teams = self._t.rest.teams
        self._t.send(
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
        self._t.call(lambda: self._t.rest.teams.delete_in_org(org, slug))


def _privacy(privacy: str) -> Privacy:
    if privacy not in PRIVACIES:
        raise ApiError(f"{privacy!r} isn't a privacy GitHub takes: {', '.join(PRIVACIES)}")
    return privacy
