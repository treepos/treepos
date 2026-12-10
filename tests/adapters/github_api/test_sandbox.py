"""The GitHub adapter against a sandbox org: the teams contract, as GitHub itself keeps it.

It runs only where `tests/support/sandbox.py` finds a sandbox org and a token that may administer
its teams. Each test starts by deleting every team in the org, children first, and waiting until
GitHub lists none. It's marked `sandbox`, and skipped wherever the sandbox is unset, as in CI's
checks; the nightly sandbox workflow sets it.

The org members contract isn't run here yet: it needs test accounts the sandbox may invite and
remove, and that accept their invitations, which the sandbox doesn't have yet.
"""

from collections.abc import Iterable
from functools import partial
from typing import Any

from githubkit import GitHub
from githubkit.exception import RequestFailed
from tests.contracts.teams import TeamsContract
from tests.support.sandbox import (
    MARKS,
    ORG,
    SETTLES_WITHIN,
    SettlesInSandbox,
    eventually,
    refuse_unless_sandbox,
    sandbox,
)

from treepos.adapters.github_api.api.errors import ApiError
from treepos.adapters.github_api.api.teams import TeamData
from treepos.adapters.github_api.githubkit_api.session import SessionClient
from treepos.adapters.github_api.githubkit_api.team_members import TeamMembersClient
from treepos.adapters.github_api.githubkit_api.teams import TeamsClient
from treepos.adapters.github_api.team_members import TeamMembersReader
from treepos.adapters.github_api.teams import TeamsReader, TeamsWriter
from treepos.github.team.model import Team
from treepos.github.team.operations import CreateTeam, TeamOperation
from treepos.github.team_member.model import TeamMember
from treepos.ports.github import Reader, Writer

pytestmark = MARKS


def clear(api: TeamsClient, org: str) -> None:
    """Every team in `org` deleted, as GitHub lists them, so an org the reader refuses, such as two
    teams treepos would know as one, is cleared too: children first, since GitHub may still be
    deleting a parent's children after it answers, and then waited for until none is listed."""
    refuse_unless_sandbox(org)
    teams = api.teams(org)
    names = {team.name: team for team in teams}
    depth = {team.slug: _depth(team, names) for team in teams}
    for team in sorted(teams, key=lambda team: depth[team.slug], reverse=True):
        try:
            api.delete_team(org, team.slug)
        except ApiError as error:
            if error.status != 404:  # anything but one already gone with its parent
                raise
    if eventually(lambda: api.teams(org), lambda left: not left):
        raise AssertionError(f"{org}'s teams are still listed {SETTLES_WITHIN}s after deletion")


def _depth(team: TeamData, names: dict[str, TeamData]) -> int:
    seen: set[str] = set()
    while team.parent is not None and team.parent in names and team.name not in seen:
        seen.add(team.name)
        team = names[team.parent]
    return len(seen)


class TestSandboxTeams(SettlesInSandbox, TeamsContract):
    org = ORG or "unset"

    def make(self, teams: Iterable[Team]) -> tuple[Reader[Team], Writer[TeamOperation]]:
        api = TeamsClient(sandbox()[0])
        reader, writer = TeamsReader(api), TeamsWriter(api)
        clear(api, self.org)
        made = [team.slug for team in teams]
        for team in teams:
            writer.run(self.org, CreateTeam(team))
        # GitHub takes a team before it shows it, so a test's writes wait for every team to show.
        live = eventually(lambda: reader.read(self.org), lambda live: set(made) <= set(live))
        if not set(made) <= set(live):  # `eventually` gives what it read last, not whether it held
            raise AssertionError(f"{self.org}'s teams {made} never all showed")
        return reader, writer


def test_github_makes_the_account_that_creates_a_team_its_maintainer() -> None:
    transport, github = sandbox()
    api = TeamsClient(transport)
    clear(api, ORG or "unset")
    TeamsWriter(api).run(ORG or "unset", CreateTeam(Team(name="made-by", privacy="closed")))
    creator = SessionClient(transport).identity()
    # Asked of GitHub itself, as the reader reads an org owner, as this account is, otherwise.
    role = eventually(partial(_role, github, "made-by", creator.login), "maintainer".__eq__)
    assert role == "maintainer"
    plain = {f"made-by/{creator.id}": TeamMember("made-by", creator.id, "member")}
    members = TeamMembersReader(TeamMembersClient(transport))
    read = eventually(lambda: members.read(ORG or "unset"), plain.__eq__)
    assert read == plain


def _role(github: GitHub[Any], team: str, login: str) -> str | None:
    """`login`'s role in `team`, as GitHub's membership answer gives it; none before it's in it,
    as GitHub answers 404."""
    try:
        answer = github.rest.teams.get_membership_for_user_in_org(ORG or "unset", team, login)
    except RequestFailed as failed:
        if failed.response.status_code == 404:
            return None
        raise
    return answer.parsed_data.role
