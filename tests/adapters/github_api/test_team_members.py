"""Team members over GitHub's API: the reader and writer, run over a fake of the client protocol,
against the team members contract and for what's particular to GitHub's API."""

from collections.abc import Iterable
from typing import Literal

import pytest
from tests.contracts.team_members import ORG, TeamMembersContract
from tests.support.api_errors import bad_gateway, not_found, retried, unprocessable
from tests.support.fake_github_api.shared import SharedFake
from tests.support.fake_github_api.team_members import FakeTeamMembersApi
from tests.support.github_data import team_data

from treepos.adapters.github_api.api.people import InvitationData
from treepos.adapters.github_api.team_members import TeamMembersReader, TeamMembersWriter
from treepos.github.org_member.model import OrgMember
from treepos.github.team.model import Team
from treepos.github.team_member.model import TeamMember
from treepos.github.team_member.operations import Add, Demote, Remove, TeamMemberOperation
from treepos.ports.github import Reader, ReadError, Writer, WriteRefused

ACCOUNTS = {2: "alice"}  # the one login a test names; any other account is `user-<id>`
DEVS = Team("devs", "closed")
MEMBERS = [OrgMember(n, "member") for n in (2, 3, 4)]


def fake_with(
    teams: Iterable[Team] = (DEVS,),
    members: Iterable[OrgMember] = MEMBERS,
    in_teams: Iterable[TeamMember] = (),
) -> FakeTeamMembersApi:
    api = FakeTeamMembersApi(SharedFake(ORG, accounts=ACCOUNTS))
    api.shared.github.seed_teams(ORG, teams)
    api.shared.github.seed_members(ORG, members)
    api.shared.github.seed_team_members(ORG, in_teams)
    return api


class TestApiTeamMembers(TeamMembersContract):
    def make(
        self, teams: Iterable[Team], members: Iterable[OrgMember], in_teams: Iterable[TeamMember]
    ) -> tuple[Reader[TeamMember], Writer[TeamMemberOperation]]:
        api = fake_with(teams, members, in_teams)
        return TeamMembersReader(api), TeamMembersWriter(api)


def test_someone_in_a_team_only_through_a_child_team_isnt_read_in_it() -> None:
    api = fake_with(
        [Team("eng", "closed"), Team("devs", "closed", "eng")],
        in_teams=[TeamMember("eng", 2), TeamMember("devs", 3)],
    )
    assert set(TeamMembersReader(api).read(ORG)) == {"eng/2", "devs/3"}


@pytest.mark.parametrize("left_out", ["role", "inherited"])
def test_a_team_whose_list_doesnt_say_whos_in_it_directly_isnt_read(
    left_out: Literal["role", "inherited"],
) -> None:
    api = fake_with(in_teams=[TeamMember("devs", 2)])
    api.omits_from_team_lists(left_out)
    with pytest.raises(ReadError, match="doesn't say who's in acme's team devs directly"):
        TeamMembersReader(api).read(ORG)


@pytest.mark.unverified
def test_an_org_owner_listed_as_a_maintainer_is_read_as_a_plain_member() -> None:
    api = fake_with(members=[OrgMember(1, "owner")], in_teams=[TeamMember("devs", 1, "maintainer")])
    assert TeamMembersReader(api).read(ORG) == {"devs/1": TeamMember("devs", 1)}


def test_someone_invited_with_the_team_is_in_it_as_a_plain_member() -> None:
    api = fake_with(in_teams=[TeamMember("devs", 2, "maintainer")])
    api.shared.github.seed_members(ORG, [OrgMember(9, "member", pending=True)])
    api.shared.github.seed_team_members(ORG, [TeamMember("devs", 9)])
    assert TeamMembersReader(api).read(ORG)["devs/9"] == TeamMember("devs", 9)


def test_someone_invited_with_the_team_and_listed_in_it_is_read_as_listed() -> None:
    api = fake_with(in_teams=[TeamMember("devs", 2, "maintainer")])
    api.shared.lists_invitation_also(ORG, InvitationData("alice", "admin"), team="devs")
    assert TeamMembersReader(api).read(ORG) == {"devs/2": TeamMember("devs", 2, "maintainer")}


def test_an_invitation_by_email_adds_no_one_to_the_team() -> None:
    api = fake_with()
    api.shared.lists_invitation_also(ORG, InvitationData(None, "direct_member"), team="devs")
    assert TeamMembersReader(api).read(ORG) == {}


def test_a_read_that_fails_is_a_read_error_never_teams_with_no_members() -> None:
    api = fake_with()
    api.shared.fail(bad_gateway())
    with pytest.raises(ReadError, match="acme's team members can't be read: GitHub answered 502"):
        TeamMembersReader(api).read(ORG)


@pytest.mark.parametrize(
    "operation",
    [Demote("devs", 2, expect={}), Remove("devs", 2, expect={})],
    ids=["demote", "remove"],
)
def test_someone_not_in_the_team_is_neither_made_plain_nor_removed(
    operation: Demote | Remove,
) -> None:
    api = fake_with()
    with pytest.raises(WriteRefused, match="account 2 isn't in acme's team devs"):
        TeamMembersWriter(api).run(ORG, operation)
    assert api.shared.writes == []


def test_an_account_with_no_login_is_refused_naming_it() -> None:
    api = fake_with()
    api.shared.account_is_gone(9)
    with pytest.raises(WriteRefused, match="account 9 in acme has no login"):
        TeamMembersWriter(api).run(ORG, Add("devs", 9))


def test_a_write_github_refuses_is_refused_naming_the_membership() -> None:
    api = fake_with(in_teams=[TeamMember("devs", 2)])
    api.shared.fail(unprocessable(), on=["remove_team_membership"])
    with pytest.raises(WriteRefused, match="account 2 in acme's team devs: GitHub answered 422"):
        TeamMembersWriter(api).run(ORG, Remove("devs", 2, expect={}))


def engineering_with_a_slug_of_githubs() -> FakeTeamMembersApi:
    api = fake_with([Team("Engineering", "closed")], in_teams=[TeamMember("engineering", 2)])
    api.shared.reslug(ORG, "engineering", "engineering-1")
    return api


def test_a_team_github_gave_another_slug_is_read_as_treepos_knows_it() -> None:
    api = engineering_with_a_slug_of_githubs()
    assert set(TeamMembersReader(api).read(ORG)) == {"engineering/2"}


def test_a_team_github_gave_another_slug_is_written_by_the_slug_github_gave() -> None:
    api = engineering_with_a_slug_of_githubs()
    TeamMembersWriter(api).run(ORG, Add("engineering", 3))  # the fake knows it only as its slug
    assert set(TeamMembersReader(api).read(ORG)) == {"engineering/2", "engineering/3"}


def listing_two_teams_of_one_slug() -> FakeTeamMembersApi:
    api = fake_with([Team("Engineering", "closed")])
    api.shared.lists_team_also(ORG, team_data("engineering", id=99, name="Engineering!"))
    return api


def test_two_teams_that_give_one_slug_are_not_read() -> None:
    with pytest.raises(ReadError, match="both engineering"):
        TeamMembersReader(listing_two_teams_of_one_slug()).read(ORG)


def test_two_teams_that_give_one_slug_are_not_written() -> None:
    api = listing_two_teams_of_one_slug()
    with pytest.raises(WriteRefused, match="both engineering"):
        TeamMembersWriter(api).run(ORG, Add("engineering", 3))
    assert api.shared.writes == []


def test_a_removal_tried_again_that_github_then_cant_find_was_carried_out() -> None:
    api = fake_with(in_teams=[TeamMember("devs", 2)])
    api.shared.fail(retried(404), on=["remove_team_membership"])
    TeamMembersWriter(api).run(ORG, Remove("devs", 2, expect={}))


def test_a_removal_github_cant_find_without_trying_it_again_is_refused() -> None:
    api = fake_with(in_teams=[TeamMember("devs", 2)])
    api.shared.fail(not_found(), on=["remove_team_membership"])
    with pytest.raises(WriteRefused, match="404"):
        TeamMembersWriter(api).run(ORG, Remove("devs", 2, expect={}))
