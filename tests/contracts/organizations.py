"""What every reader and writer of an org keeps: GitHub's rules for the org itself.

The contract's org is on GitHub Free, as the sandbox's is, and each test starts from GitHub's
settings for a new org, whatever the test before it, or a run cut short, left there.
"""

from collections.abc import Mapping

import pytest

from tests.contracts.settling import Settles
from treepos.github.organization.model import ADDRESS, Org
from treepos.github.organization.operations import UpdateOrg
from treepos.github.organization.settings import CREATING
from treepos.github.organization.value import value
from treepos.ports.github import Reader, ReadError, Writer, WriteRefused

ORG = "acme"
EACH: tuple[Mapping[str, object], ...] = (
    {"default_repository_permission": "none"},
    dict.fromkeys(CREATING, False),
    {"name": "Acme"},
    {"description": "Makes everything"},
    {"company": "Acme Corp"},
    {"email": "acme@example.com"},
    {"blog": "https://acme.test"},
    {"location": "The desert"},
    {"twitter_username": "treepos_test_1"},
    {"has_organization_projects": False},
    {"has_repository_projects": False},
    {"members_can_create_pages": False, "members_can_create_public_pages": False},
    {"members_can_fork_private_repositories": True},
    {"web_commit_signoff_required": True},
)
"""A change to each setting from what a new org has. Settings that say one thing between them, which
visibilities of repo or of Pages site members may create, are changed together."""
NOT_IN_EACH = {"billing_email": "a sandbox's is a person's, whom GitHub writes to there"}


class OrganizationsContract(Settles):
    org = ORG  # the org it's run in: a sandbox's run sets its own

    def make(self) -> tuple[Reader[Org], Writer[UpdateOrg]]:
        """A reader and a writer of org `self.org`, which is on GitHub Free and has GitHub's
        settings for a new org, but for its billing email."""
        raise NotImplementedError

    def read(self, reader: Reader[Org]) -> Org:
        return reader.read(self.org)[ADDRESS]

    def values(self, reader: Reader[Org], names: Mapping[str, object]) -> dict[str, object]:
        read = self.read(reader)
        return {name: value(read, name) for name in names}

    def change(
        self, reader: Reader[Org], writer: Writer[UpdateOrg], changes: Mapping[str, object]
    ) -> None:
        """`changes` written, and read back once they show."""
        writer.run(self.org, UpdateOrg(changes, {}))

        def shows() -> None:
            assert self.values(reader, changes) == changes

        self.settled(shows)

    def test_an_org_is_read_with_its_plan_as_github_names_it(self) -> None:
        reader, _ = self.make()
        assert self.read(reader).plan == "free"

    def test_an_org_there_is_none_of_is_a_read_error(self) -> None:
        reader, _ = self.make()
        with pytest.raises(ReadError):
            reader.read(f"{self.org}-none-such-0d6e")

    @pytest.mark.parametrize("changes", EACH, ids=[" ".join(each) for each in EACH])
    def test_each_setting_is_changed_by_itself(self, changes: Mapping[str, object]) -> None:
        reader, writer = self.make()
        before = self.values(reader, changes)
        assert not [name for name in changes if before[name] == changes[name]]
        self.change(reader, writer, changes)

    def test_an_orgs_settings_are_changed_and_read_back(self) -> None:
        reader, writer = self.make()
        changes = {"web_commit_signoff_required": True, "default_repository_permission": "none"}
        self.change(reader, writer, changes)

    def test_a_profile_setting_cleared_reads_as_empty_never_unread(self) -> None:
        reader, writer = self.make()
        self.change(reader, writer, {"blog": "https://acme.test"})
        self.change(reader, writer, {"blog": ""})

    def test_members_creating_repos_is_turned_off_and_on_again(self) -> None:
        reader, writer = self.make()
        self.change(reader, writer, dict.fromkeys(CREATING, False))
        self.change(reader, writer, dict.fromkeys(CREATING, True))

    def test_a_value_the_org_cant_hold_is_refused(self) -> None:
        _, writer = self.make()
        with pytest.raises(WriteRefused):
            writer.run(self.org, UpdateOrg({"default_repository_permission": "maintain"}, {}))
