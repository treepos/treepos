"""The GitHub adapter against a sandbox org: the team access contract, as GitHub itself keeps it.

It runs only where `tests/support/sandbox.py` finds a sandbox org and a token that may administer
its teams, its repos and its custom properties. Each test starts by deleting every team and repo in
the org, defining the custom properties a managed repo holds, and making the private repos `api`,
which holds them, and `docs`, which doesn't, waiting until each takes a change, then the test's
teams, each shown before a child names it, and its access. It's marked `sandbox`, and skipped
wherever the sandbox is unset.
"""

from collections.abc import Iterable
from functools import partial

from tests.contracts.repos import DEFINED, VALUES, tree_manages
from tests.contracts.repos import created as made
from tests.contracts.team_access import MANAGED, UNMANAGED, TeamAccessContract
from tests.support.github_data import string_properties
from tests.support.sandbox import (
    MARKS,
    ORG,
    SettlesInSandbox,
    clear_repos,
    clear_teams,
    define_only,
    eventually,
    once_settled,
    refuse_unless_sandbox,
    sandbox,
)

from treepos.adapters.github_api.api.errors import ApiError
from treepos.adapters.github_api.githubkit_api.repos import ReposClient
from treepos.adapters.github_api.githubkit_api.team_access import TeamAccessClient
from treepos.adapters.github_api.githubkit_api.teams import TeamsClient
from treepos.adapters.github_api.repos import AloneReads, ReposReader, ReposWriter
from treepos.adapters.github_api.team_access import TeamAccessReader, TeamAccessWriter
from treepos.adapters.github_api.teams import TeamsWriter
from treepos.github.repository.model import Repo
from treepos.github.team.model import Team
from treepos.github.team.operations import CreateTeam
from treepos.github.team_access.model import TeamAccess
from treepos.github.team_access.operations import Grant, TeamAccessOperation
from treepos.ports.github import Reader, Writer

pytestmark = MARKS


class TestSandboxTeamAccess(SettlesInSandbox, TeamAccessContract):
    org = ORG or "unset"

    def make(
        self, teams: Iterable[Team], granted: Iterable[TeamAccess]
    ) -> tuple[Reader[TeamAccess], Writer[TeamAccessOperation]]:
        refuse_unless_sandbox(self.org)
        transport, github = sandbox()
        teams_client = TeamsClient(transport)
        clear_teams(teams_client, self.org)
        clear_repos(transport, github, self.org)
        define_only(transport, github, self.org, string_properties(*DEFINED).values())
        repos = ReposClient(transport)
        for repo in (Repo(MANAGED, "private", properties=VALUES), Repo(UNMANAGED, "private")):
            ReposWriter(repos).run(self.org, made(repo))
            # GitHub refuses a change to a repo made moments ago, so it's waited for.
            try:
                once_settled(partial(repos.update_repo, self.org, repo.name, {"private": True}))
            except ApiError as error:
                raise AssertionError(f"repo {repo.name} never settled: {error}") from error
        for team in teams:  # parents first, each shown before a child names it
            TeamsWriter(teams_client).run(self.org, CreateTeam(team))
            shown = eventually(
                lambda: {t.slug for t in teams_client.teams(self.org)},
                lambda slugs, slug=team.slug: slug in slugs,
            )
            if team.slug not in shown:
                raise AssertionError(f"{self.org}'s team {team.slug} never showed")
        writer = TeamAccessWriter(TeamAccessClient(transport))
        for access in granted:
            writer.run(self.org, Grant(access.repo, access.team, access.role))
        alone = AloneReads()
        listing = ReposReader(repos, tree_manages, alone)
        reader = TeamAccessReader(TeamAccessClient(transport), listing.read, tree_manages, alone)
        return reader, writer
