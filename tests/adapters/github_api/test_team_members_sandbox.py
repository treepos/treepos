"""The GitHub adapter against a sandbox org: the team members contract, as GitHub itself keeps it.

It runs only where `tests/support/sandbox_people.py` finds the sandbox's spare account and its
token, beside the sandbox's own. The contract's people are the sandbox's two: Alice, and Carol who
isn't in the org, are the spare account, and the owner is the sandbox token's own account, which
GitHub makes a maintainer of each team it creates, so a team that isn't to hold it has it removed.
Each test starts and ends with no teams, its setup makes the spare account's membership what the
test wants, inviting it only where it has to, and it's out of the org once the tests are done. It's
marked `sandbox`, and skipped wherever the sandbox or the spare account's token is unset, as in CI's
checks; the nightly sandbox workflow sets them.
"""

from collections.abc import Iterable, Iterator, Mapping
from functools import partial
from typing import Any

import pytest
from tests.contracts.team_members import TeamMembersContract
from tests.support.sandbox import (
    ORG,
    SettlesInSandbox,
    clear_teams,
    eventually,
    refuse_unless_sandbox,
    sandbox,
)
from tests.support.sandbox_people import MEMBER_MARKS, leave, people, seed, taken

from treepos.adapters.github_api.githubkit_api.team_members import TeamMembersClient
from treepos.adapters.github_api.githubkit_api.teams import TeamsClient
from treepos.adapters.github_api.team_members import TeamMembersReader, TeamMembersWriter
from treepos.adapters.github_api.teams import TeamsWriter
from treepos.github.org_member.model import OrgMember
from treepos.github.team.model import Team
from treepos.github.team.operations import CreateTeam
from treepos.github.team_member.model import TeamMember
from treepos.github.team_member.operations import TeamMemberOperation
from treepos.ports.github import Reader, Writer

pytestmark = MEMBER_MARKS


@pytest.fixture(scope="module")
def member_out_after() -> Iterator[None]:
    """The spare account out of the org once the module's tests are done, whether they passed or
    not; between them, each test's `seed` makes its membership what the test wants."""
    yield
    leave(ORG or "unset")


class TestSandboxTeamMembers(SettlesInSandbox, TeamMembersContract):
    org = ORG or "unset"

    @pytest.fixture(autouse=True)
    def two_people(self, member_out_after: None) -> Iterator[None]:
        them = people()
        self.alice = self.carol = them.member.id
        self.owner = them.owner.id
        teams = TeamsClient(sandbox()[0])
        clear_teams(teams, self.org)
        yield
        clear_teams(teams, self.org)

    def make(
        self, teams: Iterable[Team], members: Iterable[OrgMember], in_teams: Iterable[TeamMember]
    ) -> tuple[Reader[TeamMember], Writer[TeamMemberOperation]]:
        refuse_unless_sandbox(self.org)
        transport, github = sandbox()
        them, made, held, seeded = people(), list(teams), list(in_teams), list(members)
        seed(self.org, seeded)
        teams_client = TeamsClient(transport)
        for team in made:  # parents first, each shown before a child names it
            TeamsWriter(teams_client).run(self.org, CreateTeam(team))
            shown = eventually(
                lambda: {t.slug for t in teams_client.teams(self.org)},
                lambda slugs, slug=team.slug: slug in slugs,
            )
            if team.slug not in shown:
                raise AssertionError(f"{self.org}'s team {team.slug} never showed")
        login = {them.owner.id: them.owner.login, them.member.id: them.member.login}
        slugs = {team.name: team.slug for team in made}
        teams_api = github.rest.teams
        for team in made:
            if not any(m.team == team.name and m.account == them.owner.id for m in held):
                remove = teams_api.remove_membership_for_user_in_org
                taken(partial(remove, self.org, team.slug, them.owner.login))
        for each in held:
            add = teams_api.add_or_update_membership_for_user_in_org
            role: Any = {"role": each.role}  # githubkit types it as its own mapping
            taken(partial(add, self.org, slugs[each.team], login[each.account], data=role))
        api = TeamMembersClient(transport)
        reader = TeamMembersReader(api)
        # Each seed shows in its role before a test writes, but someone only invited to the org,
        # who's pending in the team, whom a test's own read says how GitHub shows.
        invited = {m.account for m in seeded if m.pending}
        wanted = {f"{m.team}/{m.account}": None if m.account in invited else m.role for m in held}
        self.settled(lambda: _equal(_roles(reader.read(self.org)), wanted))
        return reader, TeamMembersWriter(api)


def _roles(read: Mapping[str, TeamMember]) -> dict[str, str | None]:
    return {at: None if m.pending else m.role for at, m in read.items()}


def _equal(read: object, wanted: object) -> None:
    assert read == wanted
