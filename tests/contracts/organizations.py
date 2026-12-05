"""What every reader of an org keeps: GitHub's answer for the org itself.

The contract's org is on GitHub Free, as the sandbox's is.
"""

import pytest

from treepos.github.organization.model import ADDRESS, Org
from treepos.ports.github import Reader, ReadError

ORG = "acme"


class OrganizationsContract:
    org = ORG  # the org it's run in: a sandbox's run sets its own

    def reader(self) -> Reader[Org]:
        """A reader of org `self.org`, which is on GitHub Free."""
        raise NotImplementedError

    def test_an_org_is_read_with_its_plan_as_github_names_it(self) -> None:
        assert self.reader().read(self.org) == {ADDRESS: Org(plan="free")}

    def test_an_org_there_is_none_of_is_a_read_error(self) -> None:
        with pytest.raises(ReadError):
            self.reader().read(f"{self.org}-none-such-0d6e")
