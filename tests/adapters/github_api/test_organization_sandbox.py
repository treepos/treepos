"""The GitHub adapter's organization against a sandbox org: the organizations contract, as GitHub
itself keeps it.

It runs only where `tests/support/sandbox.py` finds a sandbox org and a token that may administer
it. Each test starts by giving the org GitHub's settings for a new one, and leaves the org as it
ends. It's marked `sandbox`, and skipped wherever the sandbox is unset, as in CI's checks; the
nightly sandbox workflow sets it.
"""

from tests.contracts.organizations import OrganizationsContract
from tests.support.sandbox import (
    MARKS,
    ORG,
    OrgUpdatesSettling,
    SettlesInSandbox,
    sandbox,
    settings_as_new,
)

from treepos.adapters.github_api.githubkit_api.organization import OrgClient
from treepos.adapters.github_api.organization import OrgReader, OrgWriter

pytestmark = MARKS


class TestSandboxOrganizations(SettlesInSandbox, OrganizationsContract):
    org = ORG or "unset"

    def make(self) -> tuple[OrgReader, OrgWriter]:
        api = OrgClient(sandbox()[0])
        settings_as_new(api, self.org)
        return OrgReader(api), OrgWriter(OrgUpdatesSettling(api))
