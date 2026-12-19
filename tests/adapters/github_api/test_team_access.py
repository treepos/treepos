"""Teams' access to repos over GitHub's API: the reader and writer, run over a fake of the client
protocol, against the team access contract and for what's particular to GitHub's API."""

from collections.abc import Iterable

import pytest
from tests.contracts.repos import VALUES, tree_manages
from tests.contracts.team_access import MANAGED, ORG, UNMANAGED, TeamAccessContract
from tests.support.api_errors import bad_gateway, not_found, retried
from tests.support.fake_github_api.shared import SharedFake
from tests.support.fake_github_api.team_access import FakeTeamAccessApi
from tests.support.github_data import team_data

from treepos.adapters.github_api.repos import AloneReads
from treepos.adapters.github_api.team_access import TeamAccessReader, TeamAccessWriter
from treepos.github.repository.address import by_address
from treepos.github.repository.model import Repo
from treepos.github.team.model import Team
from treepos.github.team_access.model import Role, TeamAccess
from treepos.github.team_access.operations import Grant, Revoke, TeamAccessOperation
from treepos.ports.github import Reader, ReadError, Writer, WriteRefused

DEVS = Team("devs", "closed")


def adapters(
    teams: Iterable[Team] = (DEVS,), granted: Iterable[TeamAccess] = ()
) -> tuple[FakeTeamAccessApi, TeamAccessReader, TeamAccessWriter]:
    """The fake, holding repos `api` and `docs`, these teams and this access, and a reader and a
    writer over it."""
    shared = SharedFake(ORG)
    shared.github.seed_repos(
        ORG, [Repo(MANAGED, "private", properties=VALUES), Repo(UNMANAGED, "private")]
    )
    shared.github.seed_teams(ORG, teams)
    shared.github.seed_team_access(ORG, granted)
    api = FakeTeamAccessApi(shared)

    def repos(org: str) -> dict[str, Repo]:
        return by_address(shared.github.repos(org).values())

    reader = TeamAccessReader(api, repos, tree_manages, AloneReads())
    return api, reader, TeamAccessWriter(api)


class TestApiTeamAccess(TeamAccessContract):
    def make(
        self, teams: Iterable[Team], granted: Iterable[TeamAccess]
    ) -> tuple[Reader[TeamAccess], Writer[TeamAccessOperation]]:
        _, reader, writer = adapters(teams, granted)
        return reader, writer


WRITE = TeamAccess(MANAGED, "devs", "write")


@pytest.mark.parametrize(
    ("role", "sent"),
    [
        ("read", "pull"),
        ("triage", "triage"),
        ("write", "push"),
        ("maintain", "maintain"),
        ("admin", "admin"),
    ],
)
def test_a_role_is_written_by_the_name_github_takes_for_it(role: Role, sent: str) -> None:
    api, _, writer = adapters()
    writer.run(ORG, Grant(MANAGED, "devs", role))
    assert api.shared.writes == [("set_team_repo", ORG, "devs", MANAGED, sent)]


@pytest.mark.parametrize("listed", ["release-manager", None], ids=["a custom role", "none"])
def test_a_role_treepos_cant_read_is_a_read_error_never_no_access(listed: str | None) -> None:
    api, reader, _ = adapters(granted=[WRITE])
    api.lists_role_as(ORG, "devs", MANAGED, listed)
    with pytest.raises(ReadError, match="can't read"):
        reader.read(ORG)


def test_a_team_is_named_to_github_by_the_slug_github_gave_it() -> None:
    api, reader, writer = adapters(granted=[WRITE])
    api.shared.reslug(ORG, "devs", "devs-1")
    assert set(reader.read(ORG)) == {f"{MANAGED}/devs"}
    writer.run(ORG, Revoke(MANAGED, "devs", expect={}))
    assert api.shared.writes == [("remove_team_repo", ORG, "devs-1", MANAGED)]


def test_a_failing_call_is_a_read_error() -> None:
    api, reader, _ = adapters(granted=[WRITE])
    api.shared.fail(bad_gateway(), on=["team_repos"])
    with pytest.raises(ReadError):
        reader.read(ORG)


def test_a_revoke_tried_again_that_github_then_cant_find_was_made_the_first_time() -> None:
    api, _, writer = adapters(granted=[WRITE])
    api.shared.fail(retried(404), on=["remove_team_repo"])
    writer.run(ORG, Revoke(MANAGED, "devs", expect={}))


def test_a_revoke_github_cant_find_without_trying_it_again_is_refused() -> None:
    api, _, writer = adapters(granted=[WRITE])
    api.shared.fail(not_found(), on=["remove_team_repo"])
    with pytest.raises(WriteRefused):
        writer.run(ORG, Revoke(MANAGED, "devs", expect={}))


def test_a_grant_github_refuses_is_refused_naming_the_access() -> None:
    api, _, writer = adapters()
    api.shared.fail(bad_gateway(), on=["set_team_repo"])
    with pytest.raises(WriteRefused, match=f"team devs's access to {ORG}'s repo {MANAGED}"):
        writer.run(ORG, Grant(MANAGED, "devs", "read"))


def listing_two_teams_of_one_slug() -> tuple[FakeTeamAccessApi, TeamAccessReader, TeamAccessWriter]:
    api, reader, writer = adapters([Team("Engineering", "closed")])
    api.shared.lists_team_also(ORG, team_data("engineering", id=99, name="Engineering!"))
    return api, reader, writer


def test_two_teams_that_give_one_slug_are_not_read() -> None:
    _, reader, _ = listing_two_teams_of_one_slug()
    with pytest.raises(ReadError, match="both engineering"):
        reader.read(ORG)


def test_two_teams_that_give_one_slug_are_not_written() -> None:
    api, _, writer = listing_two_teams_of_one_slug()
    with pytest.raises(WriteRefused, match="both engineering"):
        writer.run(ORG, Grant(MANAGED, "engineering", "read"))
    assert api.shared.writes == []
