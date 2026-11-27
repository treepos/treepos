"""The in-memory GitHub's teams, against the teams contract."""

from collections.abc import Iterable

from tests.contracts.teams import ORG, TeamsContract

from treepos.adapters.memory_github.store import MemoryGitHub
from treepos.adapters.memory_github.teams import TeamsReader, TeamsWriter
from treepos.github.team.model import Team
from treepos.github.team.operations import TeamOperation
from treepos.ports.github import Reader, Writer


class TestMemoryTeams(TeamsContract):
    def make(self, teams: Iterable[Team]) -> tuple[Reader[Team], Writer[TeamOperation]]:
        github = MemoryGitHub(orgs=[ORG])
        writer = TeamsWriter(github)
        github.seed_teams(ORG, teams)
        return TeamsReader(github), writer
