"""What every reader and writer of an org keeps: GitHub's rules for the org itself.

The contract's org is on GitHub Free, as the sandbox's is. A sandbox's run changes its org's
settings, so each test that does sets back what it changed.
"""

import pytest

from treepos.github.organization.model import ADDRESS, Org
from treepos.github.organization.operations import UpdateOrg
from treepos.ports.github import Reader, ReadError, Writer, WriteRefused

ORG = "acme"


class OrganizationsContract:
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

    def test_an_orgs_settings_are_changed_and_read_back(self) -> None:
        reader, writer = self.make()
        before = self.read(reader)
        changes = {"web_commit_signoff_required": True, "default_repository_permission": "none"}
        writer.run(self.org, UpdateOrg(changes, {}))
        try:
            read = self.read(reader)
            assert (
                read.provider.web_commit_signoff_required,
                read.default_repository_permission,
            ) == (
                True,
                "none",
            )
        finally:
            back = {
                "web_commit_signoff_required": before.provider.web_commit_signoff_required,
                "default_repository_permission": before.default_repository_permission,
            }
            writer.run(self.org, UpdateOrg({k: v for k, v in back.items() if v is not None}, {}))

    def test_a_value_the_org_cant_hold_is_refused(self) -> None:
        _, writer = self.make()
        with pytest.raises(WriteRefused):
            writer.run(self.org, UpdateOrg({"default_repository_permission": "maintain"}, {}))
