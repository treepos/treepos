"""The GitHub adapter against a sandbox org: the teams contract, as GitHub itself keeps it.

It runs only when `TREEPOS_SANDBOX_ORG` names an org whose teams it may delete and make, and
`TREEPOS_SANDBOX_TOKEN` holds a token that may administer them. Each test starts by deleting every
team in the org, so it refuses an org without `sandbox` in its name, which a mistyped name of a
real org won't have. It's marked `sandbox`, and skipped wherever they're unset, CI included.

The org members contract isn't run here yet: it needs test accounts the sandbox may invite and
remove, and that accept their invitations, which the sandbox doesn't have yet.
"""

import os
from collections.abc import Iterable

import pytest
from tests.contracts.teams import TeamsContract

from treepos.adapters.github_api.githubkit_api import GithubkitApi, client
from treepos.adapters.github_api.teams import TeamsReader, TeamsWriter
from treepos.github.team.model import Team
from treepos.github.team.operations import CreateTeam, TeamOperation
from treepos.ports.github import Reader, Writer

ORG = os.environ.get("TREEPOS_SANDBOX_ORG")
TOKEN = os.environ.get("TREEPOS_SANDBOX_TOKEN")

pytestmark = [
    pytest.mark.sandbox,
    pytest.mark.skipif(not (ORG and TOKEN), reason="no sandbox org: set TREEPOS_SANDBOX_*"),
]


class TestSandboxTeams(TeamsContract):
    org = ORG or "unset"

    def make(self, teams: Iterable[Team]) -> tuple[Reader[Team], Writer[TeamOperation]]:
        assert "sandbox" in self.org.lower(), f"{self.org} isn't named as a sandbox: refusing"
        api = GithubkitApi(client(TOKEN or ""))
        reader, writer = TeamsReader(api), TeamsWriter(api)
        # Cleared as GitHub lists them, so an org the reader refuses, such as two teams treepos
        # would know as one, is cleared too.
        for team in api.teams(self.org):
            if team.parent is None:  # GitHub deletes a parent's children with it
                api.delete_team(self.org, team.slug)
        for team in teams:
            writer.run(self.org, CreateTeam(team))
        return reader, writer
