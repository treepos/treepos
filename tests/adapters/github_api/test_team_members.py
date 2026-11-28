"""Team members over GitHub's API: what the reader and writer ask the client protocol, and make of
it."""

from typing import Literal

import pytest

from treepos.adapters.github_api.api import ApiError, InvitationData, TeamData, TeamMemberData
from treepos.adapters.github_api.team_members import TeamMembersReader, TeamMembersWriter
from treepos.github.team_member.model import TeamMember
from treepos.github.team_member.operations import Add, Demote, Remove
from treepos.ports.github import ReadError, WriteRefused

LOGINS = {1: "will", 2: "alice", 3: "bob", 4: "carol"}
DEVS = TeamData(10, "devs", "devs", "closed", None)


class Recorded:
    """A client protocol answering from each team's listed members and invitations, and the org's
    owners, recording each write."""

    def __init__(
        self,
        listed: dict[str, list[TeamMemberData]] | None = None,
        invited: dict[str, list[InvitationData]] | None = None,
        owners: list[int] | None = None,
        *,
        fails: bool = False,
        refuses: bool = False,
        named: dict[str, str] | None = None,  # the slug GitHub gave a team, where not its name's
    ) -> None:
        self.named = named or {}
        self.listed, self.invited = listed or {}, invited or {}
        self.owners, self.fails, self.refuses = owners or [], fails, refuses
        self.in_teams = {m.account for listed in self.listed.values() for m in listed}
        self.calls = list[tuple[object, ...]]()

    def _answer(self) -> None:
        if self.fails:
            raise ApiError("GitHub answered 502: Bad Gateway", status=502)

    def teams(self, org: str) -> list[TeamData]:
        self._answer()
        return [
            TeamData(10 + i, slug, self.named.get(slug, slug), "closed", None)
            for i, slug in enumerate(self.listed)
        ]

    def team_members(self, org: str, slug: str) -> list[TeamMemberData]:
        self._answer()
        return self.listed[self._known(slug)]

    def team_invitations(self, org: str, slug: str) -> list[InvitationData]:
        self._answer()
        return self.invited.get(self._known(slug), [])

    def _known(self, named: str) -> str:
        """The team GitHub names `named`, as treepos knows it."""
        return next((at for at, n in self.named.items() if n == named), named)

    def members(self, org: str, *, role: Literal["admin", "member"]) -> list[int]:
        self._answer()
        return self.owners if role == "admin" else []

    def account_id(self, login: str) -> int:
        self._answer()
        return next(account for account, name in LOGINS.items() if name == login)

    def login(self, account_id: int) -> str:
        self._answer()
        if account_id not in LOGINS:
            raise ApiError("GitHub answered 404: Not Found", status=404)
        return LOGINS[account_id]

    def team_membership_state(self, org: str, slug: str, login: str) -> str | None:
        self._answer()
        account = next(account for account, name in LOGINS.items() if name == login)
        return "active" if account in self.in_teams else None

    def _write(self) -> None:
        self._answer()
        if self.refuses:
            raise ApiError("GitHub answered 422: Validation Failed", status=422)

    def set_team_membership(self, org: str, slug: str, login: str) -> None:
        self._write()
        self.calls.append(("set", org, slug, login))

    def remove_team_membership(self, org: str, slug: str, login: str) -> None:
        self._write()
        self.calls.append(("remove", org, slug, login))


def direct(account: int, role: str = "member") -> TeamMemberData:
    return TeamMemberData(account, role, inherited=False)


def test_each_teams_direct_members_are_read_with_their_role() -> None:
    reader = TeamMembersReader(Recorded({"devs": [direct(2), direct(3, "maintainer")], "ops": []}))
    assert reader.read("acme") == {
        "devs/2": TeamMember("devs", 2),
        "devs/3": TeamMember("devs", 3, "maintainer"),
    }


def test_someone_in_a_team_only_through_a_child_team_isnt_read_in_it() -> None:
    listed = {"eng": [direct(2), TeamMemberData(3, "member", inherited=True)], "devs": [direct(3)]}
    assert set(TeamMembersReader(Recorded(listed)).read("acme")) == {"eng/2", "devs/3"}


@pytest.mark.parametrize(
    "listed",
    [TeamMemberData(2, "member", inherited=None), TeamMemberData(2, None, inherited=False)],
    ids=["no inherited", "no role"],
)
def test_a_team_whose_list_doesnt_say_whos_in_it_directly_isnt_read(listed: TeamMemberData) -> None:
    with pytest.raises(ReadError, match="doesn't say who's in acme's team devs directly"):
        TeamMembersReader(Recorded({"devs": [listed]})).read("acme")


@pytest.mark.unverified
def test_an_org_owner_listed_as_a_maintainer_is_read_as_a_plain_member() -> None:
    reader = TeamMembersReader(Recorded({"devs": [direct(1, "maintainer")]}, owners=[1]))
    assert reader.read("acme") == {"devs/1": TeamMember("devs", 1)}


def test_someone_invited_with_the_team_is_in_it_as_a_plain_member_unless_listed() -> None:
    invited = {"devs": [InvitationData("bob", "direct_member"), InvitationData("alice", "admin")]}
    invited["devs"].append(InvitationData(None, "direct_member"))  # by email: no account
    reader = TeamMembersReader(Recorded({"devs": [direct(2, "maintainer")]}, invited))
    assert reader.read("acme") == {
        "devs/2": TeamMember("devs", 2, "maintainer"),
        "devs/3": TeamMember("devs", 3),
    }


def test_a_read_that_fails_is_a_read_error_never_teams_with_no_members() -> None:
    with pytest.raises(ReadError, match="acme's team members can't be read: GitHub answered 502"):
        TeamMembersReader(Recorded(fails=True)).read("acme")


def test_adding_and_making_a_member_plain_are_one_call_by_login_and_removing_another() -> None:
    api = Recorded({"devs": [direct(3, "maintainer"), direct(4)]})
    writer = TeamMembersWriter(api)
    writer.run("acme", Add("devs", 2))
    writer.run("acme", Demote("devs", 3, expect={}))
    writer.run("acme", Remove("devs", 4, expect={}))
    assert api.calls == [
        ("set", "acme", "devs", "alice"),
        ("set", "acme", "devs", "bob"),
        ("remove", "acme", "devs", "carol"),
    ]


def test_someone_not_in_the_team_is_neither_made_plain_nor_removed() -> None:
    api = Recorded({"devs": []})
    for operation in (Demote("devs", 2, expect={}), Remove("devs", 2, expect={})):
        with pytest.raises(WriteRefused, match="account 2 isn't in acme's team devs"):
            TeamMembersWriter(api).run("acme", operation)
    assert api.calls == []


def test_an_account_with_no_login_is_refused_naming_it() -> None:
    with pytest.raises(WriteRefused, match="account 9 in acme has no login"):
        TeamMembersWriter(Recorded()).run("acme", Add("devs", 9))


def test_a_write_github_refuses_is_refused_naming_the_membership() -> None:
    api = Recorded({"devs": [direct(2)]}, refuses=True)
    with pytest.raises(WriteRefused, match="account 2 in acme's team devs: GitHub answered 422"):
        TeamMembersWriter(api).run("acme", Remove("devs", 2, expect={}))


def test_a_team_github_gave_another_slug_is_read_and_written_as_treepos_knows_it() -> None:
    api = Recorded({"engineering": [direct(2)]}, named={"engineering": "engineering-1"})
    assert set(TeamMembersReader(api).read("acme")) == {"engineering/2"}
    TeamMembersWriter(api).run("acme", Add("engineering", 3))
    assert api.calls == [("set", "acme", "engineering-1", "bob")]


def test_two_teams_that_give_one_slug_are_neither_read_nor_written() -> None:
    api = Recorded({"engineering": [], "Engineering!": []})
    with pytest.raises(ReadError, match="both engineering"):
        TeamMembersReader(api).read("acme")
    with pytest.raises(WriteRefused, match="both engineering"):
        TeamMembersWriter(api).run("acme", Add("engineering", 3))
    assert api.calls == []
