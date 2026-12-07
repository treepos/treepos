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
        writer.run(self.org, UpdateOrg(changes, {}))
        try:
            yield
        finally:
            was = {k: v for k, v in ((n, value(before, n)) for n in changes) if v is not None}
            writer.run(self.org, UpdateOrg(was, {}))

            def restored() -> None:
                read = self.read(reader)
                assert {name: value(read, name) for name in was} == was

            self.settled(restored)  # so the next test reads the org as it was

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
