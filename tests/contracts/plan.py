"""What every reader of an org's plan keeps: GitHub's answer for it.

The contract's org is on GitHub Free, as the sandbox's is.
"""

import pytest

from treepos.ports.github import PlanReader, ReadError

ORG = "acme"


class PlanContract:
    org = ORG  # the org it's run in: a sandbox's run sets its own

    def reader(self) -> PlanReader:
        """A reader of org `self.org`'s plan, which is GitHub Free."""
        raise NotImplementedError

    def test_an_orgs_plan_is_read_as_github_names_it(self) -> None:
        assert self.reader().plan(self.org) == "free"

    def test_an_org_there_is_none_of_is_a_read_error(self) -> None:
        with pytest.raises(ReadError):
            self.reader().plan(f"{self.org}-none-such-0d6e")
