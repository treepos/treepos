"""The fake of GitHub's teams endpoints, over the in-memory GitHub's teams writer.

What it owns of how GitHub shows a team, its slug and its parent as a name, is the shared fake's,
since the team members' client lists teams too.
"""

from collections.abc import Mapping
from typing import Any, cast

from tests.support.fake_github_api.shared import SharedFake
from treepos.adapters.github_api.api.teams import TeamData
from treepos.adapters.memory_github.teams import TeamsWriter
from treepos.github.team.model import Privacy, Team
from treepos.github.team.operations import CreateTeam, DeleteTeam, UpdateTeam


class FakeTeamsApi:
    def __init__(self, shared: SharedFake) -> None:
        self.shared = shared

    def teams(self, org: str) -> list[TeamData]:
        return self.shared.teams(org)

    def create_team(
        self,
        org: str,
        *,
        name: str,
        privacy: str,
        parent_id: int | None,
        provider: Mapping[str, object] | None = None,
    ) -> None:
        self.shared.call_writing("create_team", org, name, privacy, parent_id, dict(provider or {}))
        self.shared.known(org)
        parent = None if parent_id is None else self.shared.parent(org, parent_id)
        settings = dict(provider or {})
        team = Team(
            name,
            cast("Privacy", privacy),
            parent,
            description=cast("str | None", settings.get("description")),
            notification_setting=cast("Any", settings.get("notification_setting")),
        )
        self.shared.write(lambda: TeamsWriter(self.shared.github).run(org, CreateTeam(team)))

    def update_team(self, org: str, slug: str, changes: Mapping[str, object]) -> None:
        self.shared.call_writing("update_team", org, slug, dict(changes))
        key = self.shared.team(org, slug)
        model = {k: v for k, v in changes.items() if k != "parent_team_id"}
        if "parent_team_id" in changes:
            parent = changes["parent_team_id"]
            model["parent"] = (
                None if parent is None else self.shared.parent(org, int(cast("int", parent)))
            )
        self.shared.write(
            lambda: TeamsWriter(self.shared.github).run(
                org, UpdateTeam(key, changes=model, expect={})
            )
        )
        if "name" in changes:  # a renamed team's slug is its name's again
            self.shared.renamed(org, str(changes["name"]))

    def delete_team(self, org: str, slug: str) -> None:
        self.shared.call_writing("delete_team", org, slug)
        key = self.shared.team(org, slug)
        self.shared.write(
            lambda: TeamsWriter(self.shared.github).run(org, DeleteTeam(key, expect={}))
        )
