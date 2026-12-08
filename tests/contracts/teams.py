"""What every reader and writer of GitHub teams keeps: GitHub's rules for teams.

A test marked `unverified` states a rule research doesn't record from GitHub's docs, to confirm
against a sandbox org; the rest are rules research records.
"""

from collections.abc import Iterable, Mapping

import pytest

from tests.contracts.settling import Settles
from treepos.github.team.model import Team
from treepos.github.team.operations import CreateTeam, DeleteTeam, TeamOperation, UpdateTeam
from treepos.ports.github import Reader, ReadError, Writer, WriteRefused

ORG = "acme"
ENGINEERING = Team(name="Engineering", privacy="closed")
DEVS = Team(name="devs", privacy="closed", parent="engineering")

ALONE = Team(name="devs", privacy="closed")
EACH: tuple[tuple[Team, Mapping[str, object]], ...] = (
    (ALONE, {"privacy": "secret"}),
    (Team(name="devs", privacy="secret"), {"privacy": "closed"}),
    (ALONE, {"parent": "engineering"}),
    (DEVS, {"parent": None}),
    (ALONE, {"description": "The devs"}),
    (Team(name="devs", privacy="closed", description="The devs"), {"description": ""}),
    (ALONE, {"notification_setting": "notifications_disabled"}),
)
"""A change to each setting, from a team that has another value of it."""
NOT_IN_EACH = {"name": "changed in a test of its own, as the team is then found by another"}


class TeamsContract(Settles):
    org = ORG  # the org it's run in: a sandbox's run sets its own

    def make(self, teams: Iterable[Team]) -> tuple[Reader[Team], Writer[TeamOperation]]:
        """A reader and a writer over org `self.org`, holding exactly these teams."""
        raise NotImplementedError

    def teams(self, *teams: Team) -> tuple[Reader[Team], Writer[TeamOperation]]:
        return self.make(teams)

    def test_an_orgs_teams_are_read_by_slug_each_with_its_id(self) -> None:
        reader, _ = self.teams(ENGINEERING, DEVS)

        def shows() -> None:
            live = reader.read(self.org)
            assert set(live) == {"engineering", "devs"}
            assert live["devs"].parent == "engineering"
            assert all(team.id is not None for team in live.values())

        self.settled(shows)

    def test_an_org_that_cant_be_read_is_a_read_error_never_an_org_with_no_teams(self) -> None:
        reader, _ = self.teams()
        with pytest.raises(ReadError):
            reader.read("no-such-org")

    def test_a_created_team_is_read_back_with_an_id_of_its_own(self) -> None:
        reader, writer = self.teams(ENGINEERING)
        writer.run(self.org, CreateTeam(DEVS))

        def shows() -> None:
            live = reader.read(self.org)
            created = live["devs"]
            assert (created.name, created.privacy, created.parent) == (
                "devs",
                "closed",
                "engineering",
            )
            assert created.id is not None
            assert created.id != live["engineering"].id

        self.settled(shows)

    def test_an_org_with_no_teams_reads_as_none(self) -> None:
        reader, _ = self.teams()
        self.settled(lambda: _assert_equal(reader.read(self.org), {}))

    def test_a_team_isnt_created_where_its_slug_is_taken(self) -> None:
        _, writer = self.teams(Team(name="Devs", privacy="secret"))
        with pytest.raises(WriteRefused):
            writer.run(self.org, CreateTeam(Team(name="devs", privacy="secret")))

    def test_a_team_is_created_only_under_a_parent_that_exists(self) -> None:
        _, writer = self.teams()
        with pytest.raises(WriteRefused):
            writer.run(self.org, CreateTeam(DEVS))

    def test_github_nests_no_secret_team(self) -> None:
        _, writer = self.teams(ENGINEERING)
        with pytest.raises(WriteRefused):
            writer.run(
                self.org, CreateTeam(Team(name="devs", privacy="secret", parent="engineering"))
            )

    @pytest.mark.parametrize(
        ("live", "operation"),
        [((), CreateTeam(DEVS)), ((ALONE,), UpdateTeam("devs", {"parent": "engineering"}, {}))],
        ids=["created", "moved"],
    )
    def test_a_team_isnt_put_under_a_secret_one(
        self, live: tuple[Team, ...], operation: TeamOperation
    ) -> None:
        _, writer = self.teams(Team(name="Engineering", privacy="secret"), *live)
        with pytest.raises(WriteRefused):
            writer.run(self.org, operation)

    def test_a_rename_keeps_the_team_and_its_children_follow(self) -> None:
        reader, writer = self.teams(ENGINEERING, DEVS)
        before: list[int | None] = []
        self.settled(lambda: before.append(reader.read(self.org)["engineering"].id))
        writer.run(self.org, UpdateTeam("engineering", changes={"name": "Eng"}, expect={}))

        def shows() -> None:
            live = reader.read(self.org)
            assert (live["eng"].id, live["devs"].parent) == (before[-1], "eng")
            assert "engineering" not in live

        self.settled(shows)

    @pytest.mark.parametrize(
        ("team", "changes"),
        EACH,
        ids=[f"{n} to {v or 'none'}" for _, c in EACH for n, v in c.items()],
    )
    def test_each_setting_is_changed_by_itself(
        self, team: Team, changes: Mapping[str, object]
    ) -> None:
        reader, writer = self.teams(ENGINEERING, team)

        def reads() -> dict[str, object]:
            live = reader.read(self.org)["devs"]
            return {name: getattr(live, name) for name in changes}

        def differs() -> None:
            before = reads()
            assert not [name for name in changes if before[name] == changes[name]]

        self.settled(differs)  # else the change would show without being made
        writer.run(self.org, UpdateTeam("devs", changes=changes, expect={}))
        self.settled(lambda: _assert_equal(reads(), changes))

    @pytest.mark.parametrize("slug", ["engineering", "devs"], ids=["with a child", "with a parent"])
    def test_a_team_with_a_parent_or_a_child_isnt_made_secret(self, slug: str) -> None:
        _, writer = self.teams(ENGINEERING, DEVS)
        with pytest.raises(WriteRefused):
            writer.run(self.org, UpdateTeam(slug, changes={"privacy": "secret"}, expect={}))

    def test_an_owner_deleting_a_team_deletes_its_children_with_it(self) -> None:
        reader, writer = self.teams(ENGINEERING, DEVS)
        writer.run(self.org, DeleteTeam("engineering", expect={}))
        self.settled(lambda: _assert_equal(reader.read(self.org), {}))

    @pytest.mark.parametrize("parent", ["devs", "engineering"], ids=["a child", "itself"])
    def test_following_parents_never_comes_back_to_the_team(self, parent: str) -> None:
        _, writer = self.teams(ENGINEERING, DEVS)
        with pytest.raises(WriteRefused):
            writer.run(self.org, UpdateTeam("engineering", changes={"parent": parent}, expect={}))

    def test_only_a_teams_name_privacy_and_parent_are_changed(self) -> None:
        _, writer = self.teams(ENGINEERING)
        with pytest.raises(WriteRefused):
            writer.run(self.org, UpdateTeam("engineering", changes={"id": 99}, expect={}))

    def test_a_write_to_an_org_that_doesnt_exist_is_refused(self) -> None:
        _, writer = self.teams()
        with pytest.raises(WriteRefused):
            writer.run("no-such-org", CreateTeam(ENGINEERING))

    @pytest.mark.parametrize(
        "operation",
        [
            UpdateTeam("devs", changes={"privacy": "closed"}, expect={}),
            DeleteTeam("devs", expect={}),
        ],
        ids=["changing", "deleting"],
    )
    def test_changing_or_deleting_a_team_that_doesnt_exist_is_refused(
        self, operation: TeamOperation
    ) -> None:
        _, writer = self.teams()
        with pytest.raises(WriteRefused):
            writer.run(self.org, operation)

    def test_a_team_is_made_with_its_description_and_notification_setting(self) -> None:
        reader, writer = self.teams()
        writer.run(self.org, CreateTeam(Team("devs", "secret", description="The devs")))

        def shows() -> None:
            read = reader.read(self.org)["devs"]
            assert (read.description, read.notification_setting) == (
                "The devs",
                "notifications_enabled",
            )

        self.settled(shows)

    def test_a_teams_description_and_notification_setting_are_changed(self) -> None:
        reader, writer = self.teams(Team("devs", "secret", description="The devs"))
        quiet = {"notification_setting": "notifications_disabled", "description": ""}
        writer.run(self.org, UpdateTeam("devs", changes=quiet, expect={}))

        def shows() -> None:
            read = reader.read(self.org)["devs"]
            assert (read.description, read.notification_setting) == ("", "notifications_disabled")

        self.settled(shows)


def _assert_equal(found: object, wanted: object) -> None:
    assert found == wanted
