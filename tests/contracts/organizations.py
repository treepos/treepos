"""What every reader and writer of an org keeps: GitHub's rules for the org itself.

The contract's org is on GitHub Free, as the sandbox's is. A sandbox's run changes its org's
settings, so each test that does sets back what it changed, or leaves it as GitHub gives a new org.
"""

from collections.abc import Generator, Mapping
from contextlib import contextmanager

import pytest

from tests.contracts.settling import Settles
from treepos.github.organization.model import ADDRESS, Org
from treepos.github.organization.operations import UpdateOrg
from treepos.github.organization.settings import CREATING, value
from treepos.ports.github import Reader, ReadError, Writer, WriteRefused

ORG = "acme"
CREATES_REPOS = (
    "members_can_create_repositories",
    "members_can_create_public_repositories",
    "members_can_create_private_repositories",
)
CREATES_PAGES = ("members_can_create_pages", "members_can_create_public_pages")
EACH: tuple[Mapping[str, tuple[object, object]], ...] = (
    {"default_repository_permission": ("none", "read")},
    dict.fromkeys(CREATES_REPOS, (True, False)),
    {"name": ("Acme", "Acme Two")},
    {"description": ("Makes everything", "Makes more")},
    {"company": ("Acme Corp", "Acme Two Corp")},
    {"email": ("acme@example.com", "two@example.com")},
    {"blog": ("https://acme.test", "https://two.acme.test")},
    {"location": ("The desert", "The sea")},
    {"twitter_username": ("treepos_test_1", "treepos_test_2")},
    {"has_organization_projects": (True, False)},
    {"has_repository_projects": (True, False)},
    dict.fromkeys(CREATES_PAGES, (True, False)),
    {"members_can_fork_private_repositories": (True, False)},
    {"web_commit_signoff_required": (True, False)},
)
"""Two values of each setting, the one an org doesn't have being what it's changed to, as a
sandbox's org is kept with whatever it has. Settings that say one thing between them, which
visibilities of repo or of Pages site members may create, are changed together."""
NOT_IN_EACH = {"billing_email": "a sandbox's is a person's, whom GitHub writes to there"}


class OrganizationsContract(Settles):
    org = ORG  # the org it's run in: a sandbox's run sets its own

    def make(self) -> tuple[Reader[Org], Writer[UpdateOrg]]:
        """A reader and a writer of org `self.org`, which is on GitHub Free."""
        raise NotImplementedError

    def read(self, reader: Reader[Org]) -> Org:
        return reader.read(self.org)[ADDRESS]

    def test_an_org_is_read_with_its_plan_as_github_names_it(self) -> None:
        reader, _ = self.make()
        assert self.read(reader).plan == "free"

    def test_an_org_there_is_none_of_is_a_read_error(self) -> None:
        reader, _ = self.make()
        with pytest.raises(ReadError):
            reader.read(f"{self.org}-none-such-0d6e")

    @contextmanager
    def changed(
        self, reader: Reader[Org], writer: Writer[UpdateOrg], changes: Mapping[str, object]
    ) -> Generator[None]:
        """`changes` written, and written back as they were on the way out, since a sandbox's org
        is kept."""
        before = self.read(reader)
        try:
            writer.run(self.org, UpdateOrg(changes, {}))
            yield
        finally:
            was = {k: v for k, v in ((n, value(before, n)) for n in changes) if v is not None}
            writer.run(self.org, UpdateOrg(was, {}))

            def restored() -> None:
                read = self.read(reader)
                assert {name: value(read, name) for name in was} == was

            self.settled(restored)  # so the next test reads the org as it was

    @pytest.mark.parametrize("values", EACH, ids=[" ".join(each) for each in EACH])
    def test_each_setting_is_changed_by_itself(
        self, values: Mapping[str, tuple[object, object]]
    ) -> None:
        reader, writer = self.make()
        before = self.read(reader)
        first, (has, _) = next(iter(values.items()))
        to = 1 if value(before, first) == has else 0  # one way for all, as they go together
        changes = {name: each[to] for name, each in values.items()}
        with self.changed(reader, writer, changes):

            def shows() -> None:
                read = self.read(reader)
                assert {name: value(read, name) for name in changes} == changes

            self.settled(shows)

    def test_an_orgs_settings_are_changed_and_read_back(self) -> None:
        reader, writer = self.make()
        changes = {"web_commit_signoff_required": True, "default_repository_permission": "none"}
        with self.changed(reader, writer, changes):

            def shows() -> None:
                read = self.read(reader)
                signoff = read.provider.web_commit_signoff_required
                assert (signoff, read.default_repository_permission) == (True, "none")

            self.settled(shows)

    def test_a_profile_setting_cleared_reads_as_empty_never_unread(self) -> None:
        reader, writer = self.make()
        with self.changed(reader, writer, {"blog": "https://acme.test"}):
            writer.run(self.org, UpdateOrg({"blog": ""}, {}))

            def shows() -> None:
                assert self.read(reader).provider.blog == ""

            self.settled(shows)

    def test_a_profile_setting_is_set_and_read_back(self) -> None:
        reader, writer = self.make()
        with self.changed(reader, writer, {"blog": "https://acme.test"}):

            def shows() -> None:
                assert self.read(reader).provider.blog == "https://acme.test"

            self.settled(shows)

    def test_members_creating_repos_is_turned_off_and_on_again(self) -> None:
        reader, writer = self.make()
        for creating in (False, True):  # on last, as GitHub gives a new org
            changes = dict.fromkeys(CREATING, creating)
            writer.run(self.org, UpdateOrg(changes, {}))

            def shows(changes: Mapping[str, object] = changes) -> None:
                read = self.read(reader)
                assert {name: value(read, name) for name in changes} == changes

            self.settled(shows)

    def test_a_value_the_org_cant_hold_is_refused(self) -> None:
        _, writer = self.make()
        with pytest.raises(WriteRefused):
            writer.run(self.org, UpdateOrg({"default_repository_permission": "maintain"}, {}))
