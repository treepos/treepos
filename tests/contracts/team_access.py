"""What every reader and writer of teams' access to repos keeps: GitHub's rules for it.

Each test runs in an org with two private repos, `api`, which the tree manages, and `docs`, which
it doesn't, and the teams it's given. A test marked `unverified` states a rule research doesn't
record from GitHub's docs, to confirm against a sandbox org; the rest are rules research records.
"""

from collections.abc import Iterable

import pytest

from tests.contracts.settling import Settles
from treepos.github.team.model import Team
from treepos.github.team_access.model import ROLES, Role, TeamAccess
from treepos.github.team_access.operations import Change, Grant, Revoke, TeamAccessOperation
from treepos.ports.github import Reader, ReadError, Writer, WriteRefused

ORG = "acme"
MANAGED, UNMANAGED = "api", "docs"  # the repos each test's org holds
DEVS = Team("devs", "closed")


class TeamAccessContract(Settles):
    org = ORG  # the org it's run in: a sandbox's run sets its own

    def make(
        self, teams: Iterable[Team], granted: Iterable[TeamAccess]
    ) -> tuple[Reader[TeamAccess], Writer[TeamAccessOperation]]:
        """A reader and a writer over org `self.org`, holding repos `api` and `docs` and exactly
        these teams, with exactly this access."""
        raise NotImplementedError

    def devs(self, *granted: TeamAccess) -> tuple[Reader[TeamAccess], Writer[TeamAccessOperation]]:
        """Team devs, with this access."""
        return self.make((DEVS,), granted)

    def reads(self, reader: Reader[TeamAccess], *granted: TeamAccess) -> None:
        """The org's managed repos read as giving exactly this access, once GitHub shows it."""
        wanted = {f"{a.repo}/{a.team}": a for a in granted}
        self.settled(lambda: _equal(reader.read(self.org), wanted))

    @pytest.mark.unverified  # each role is listed by the name GitHub takes for it
    def test_a_teams_access_is_read_by_repo_and_team_with_its_role(self) -> None:
        reader, _ = self.devs(TeamAccess(MANAGED, "devs", "write"))
        self.reads(reader, TeamAccess(MANAGED, "devs", "write"))

    def test_access_to_a_repo_the_tree_doesnt_manage_isnt_read(self) -> None:
        reader, _ = self.devs(TeamAccess(UNMANAGED, "devs", "write"))
        self.reads(reader)

    def test_an_org_that_cant_be_read_is_a_read_error_never_one_with_no_access(self) -> None:
        reader, _ = self.devs()
        with pytest.raises(ReadError):
            reader.read("no-such-org")

    @pytest.mark.unverified
    @pytest.mark.parametrize("role", ROLES)
    def test_a_team_is_granted_any_role_github_has(self, role: Role) -> None:
        reader, writer = self.devs()
        writer.run(self.org, Grant(MANAGED, "devs", role))
        self.reads(reader, TeamAccess(MANAGED, "devs", role))

    @pytest.mark.unverified
    def test_a_teams_role_is_changed(self) -> None:
        reader, writer = self.devs(TeamAccess(MANAGED, "devs", "write"))
        writer.run(self.org, Change(MANAGED, "devs", "triage", expect={}))
        self.reads(reader, TeamAccess(MANAGED, "devs", "triage"))

    @pytest.mark.unverified
    def test_granting_a_team_access_it_has_sets_its_role(self) -> None:
        reader, writer = self.devs(TeamAccess(MANAGED, "devs", "admin"))
        writer.run(self.org, Grant(MANAGED, "devs", "read"))
        self.reads(reader, TeamAccess(MANAGED, "devs", "read"))

    def test_a_teams_access_is_revoked(self) -> None:
        reader, writer = self.devs(TeamAccess(MANAGED, "devs", "write"))
        writer.run(self.org, Revoke(MANAGED, "devs", expect={}))
        self.reads(reader)

    @pytest.mark.unverified
    def test_revoking_access_a_team_doesnt_have_leaves_it_as_it_was(self) -> None:
        reader, writer = self.devs()
        writer.run(self.org, Revoke(MANAGED, "devs", expect={}))
        self.reads(reader)

    @pytest.mark.unverified
    def test_a_team_with_access_only_through_its_parent_isnt_read_with_it(self) -> None:
        eng, devs = Team("eng", "closed"), Team("devs", "closed", parent="eng")
        reader, _ = self.make((eng, devs), (TeamAccess(MANAGED, "eng", "write"),))
        self.reads(reader, TeamAccess(MANAGED, "eng", "write"))

    def test_granting_access_to_a_repo_thats_not_there_is_refused(self) -> None:
        _, writer = self.devs()
        with pytest.raises(WriteRefused):
            writer.run(self.org, Grant("no-such-repo", "devs", "read"))

    def test_granting_access_for_a_team_thats_not_there_is_refused(self) -> None:
        _, writer = self.devs()
        with pytest.raises(WriteRefused):
            writer.run(self.org, Grant(MANAGED, "no-such-team", "read"))


def _equal(read: object, wanted: object) -> None:
    assert read == wanted
