"""The GitHub adapter against a sandbox org: the teams contract, as GitHub itself keeps it.

It runs only where `tests/support/sandbox.py` finds a sandbox org and a token that may administer
its teams. Each test starts by deleting every team in the org, children first, and waiting until
GitHub lists none. It's marked `sandbox`, and skipped wherever the sandbox is unset, as in CI's
checks; the nightly sandbox workflow sets it.

It also shows GitHub holds the form treepos checks a team's name to (`github/team/name.py`), and
gives a team the slug treepos derives from its name (`github/team/slug.py`): it makes a team under
each name at the edge of what treepos takes, and each name treepos refuses GitHub refuses: one
blank, and one too long, which GitHub refuses or doesn't keep as sent. Those tests delete every
team again after, whether they pass or not.

The org members contract isn't run here yet: it needs test accounts the sandbox may invite and
remove, and that accept their invitations, which the sandbox doesn't have yet.
"""

import re
from collections.abc import Iterable, Iterator
from functools import partial
from typing import Any

import pytest
from githubkit import GitHub
from githubkit.exception import RequestFailed
from tests.contracts.teams import TeamsContract
from tests.support.rate_limits import STOP
from tests.support.sandbox import (
    MARKS,
    ORG,
    SETTLES_WITHIN,
    SettlesInSandbox,
    eventually,
    refuse_unless_sandbox,
    refused,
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
from treepos.github.team.name import LONGEST
from treepos.github.team.operations import CreateTeam, TeamOperation
from treepos.github.team.slug import slug
from treepos.github.team_member.model import TeamMember
from treepos.ports.github import Reader, Writer

pytestmark = MARKS


def clear(api: TeamsClient, org: str) -> None:
    """Every team in `org` deleted, as GitHub lists them, so an org the reader refuses, such as two
    teams treepos would know as one, is cleared too: children first, since GitHub may still be
    deleting a parent's children after it answers, and then waited for until none is listed; none
    once the run has stopped at a rate limit (`rate_limits.py`)."""
    refuse_unless_sandbox(org)
    if STOP.stopped:
        return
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


@pytest.fixture
def no_teams() -> Iterator[TeamsClient]:
    """The teams client, the org with no teams before the test and after it, whether it passed or
    not."""
    api = TeamsClient(sandbox()[0])
    clear(api, ORG or "unset")
    yield api
    clear(api, ORG or "unset")


def _create(api: TeamsClient, name: str) -> None:
    TeamsWriter(api).run(ORG or "unset", CreateTeam(Team(name, "closed")))


def _listed(api: TeamsClient) -> list[TeamData]:
    """The org's teams, once GitHub lists one."""
    return eventually(lambda: api.teams(ORG or "unset"), bool)


# GitHub documents the rule and its example, the first three; the rest follow treepos's reading.
@pytest.mark.parametrize(
    "name",
    [
        pytest.param("devs", id="already a slug"),
        pytest.param("Platform Security", id="spaces and capitals"),
        pytest.param("My TEam Näme", id="github's example"),
        pytest.param("  ops  ", marks=pytest.mark.unverified, id="edges"),
        pytest.param("a & b", marks=pytest.mark.unverified, id="an ampersand"),
        pytest.param("a\N{EN DASH}b", marks=pytest.mark.unverified, id="an en dash"),
        pytest.param("release_managers", marks=pytest.mark.unverified, id="an underscore"),
        pytest.param("_", marks=pytest.mark.unverified, id="only an underscore"),
        pytest.param("v1.2", marks=pytest.mark.unverified, id="a dot"),
        pytest.param("Søren", marks=pytest.mark.unverified, id="a letter with no accent to drop"),
        pytest.param("Æsir Straße", marks=pytest.mark.unverified, id="more such letters"),
        pytest.param("Łódź Œuvre Þór Đorđe", marks=pytest.mark.unverified, id="and more"),
        pytest.param(
            "aĸb aŉb aŋb aŧb aħb aŀb aĳb a\N{LATIN SMALL LETTER DOTLESS I}b",
            marks=pytest.mark.unverified,
            id="the rest",
        ),
        pytest.param("Việt", marks=pytest.mark.unverified, id="an accent outside the table"),
        pytest.param(
            "a\N{MULTIPLICATION SIGN}b", marks=pytest.mark.unverified, id="a multiplication sign"
        ),
        pytest.param("!!!", marks=pytest.mark.unverified, id="only punctuation"),
        pytest.param("チーム", marks=pytest.mark.unverified, id="no latin letters"),
    ],
)
def test_github_gives_a_team_the_slug_treepos_derives_from_its_name(
    name: str, no_teams: TeamsClient
) -> None:
    _create(no_teams, name)
    listed = [team.slug for team in _listed(no_teams)]
    assert len(listed) == 1, listed
    # GitHub may number a slug a team it deleted lately still holds, as `team-1`: treepos reads the
    # slug GitHub gave, so only the slug before the number is treepos's to derive.
    assert re.fullmatch(rf"{re.escape(slug(name))}(-\d+)?", listed[0]), (
        f"{listed[0]!r} vs {slug(name)!r}"
    )


@pytest.mark.unverified
def test_github_takes_a_team_name_as_long_as_treepos_does(no_teams: TeamsClient) -> None:
    name = "x" * LONGEST
    _create(no_teams, name)
    assert [team.name for team in _listed(no_teams)] == [name]


@pytest.mark.unverified
def test_github_refuses_or_cuts_a_team_name_longer_than_treepos_takes(
    no_teams: TeamsClient,
) -> None:
    name = "x" * (LONGEST + 1)
    if refused(partial(_create, no_teams, name)):
        return
    made = _listed(no_teams)
    assert made, f"GitHub took a team named {name!r} but never listed it"
    assert name not in [team.name for team in made]


@pytest.mark.unverified
@pytest.mark.parametrize("name", ["", "   "], ids=["empty", "blank"])
def test_github_refuses_a_blank_team_name(name: str, no_teams: TeamsClient) -> None:
    taken = not refused(partial(_create, no_teams, name))
    assert not taken, f"GitHub took a team named {name!r}: {_listed(no_teams)}"
