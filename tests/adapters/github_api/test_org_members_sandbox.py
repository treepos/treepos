"""The GitHub adapter against a sandbox org: the org members contract, as GitHub itself keeps it.

It runs only where `tests/support/sandbox_people.py` finds the sandbox's spare account and its
token, beside the sandbox's own. The contract's people are the sandbox's two: Alice, and Carol whom
a test invites, are the spare account, and the owner is the sandbox token's own account, which every
read leaves out unless a test seeded it, as the org always holds it. Each test's setup makes the
spare account's membership what the test wants, inviting it only where it has to, and it's out of
the org once the tests are done. It's marked `sandbox`, and skipped wherever the sandbox or the
spare account's token is unset, as in CI's checks; the nightly sandbox workflow sets them.
"""

from collections.abc import Iterable, Iterator, Mapping

import pytest
from tests.contracts.org_members import OrgMembersContract
from tests.support.sandbox import ORG, SettlesInSandbox, sandbox
from tests.support.sandbox_people import MEMBER_MARKS, leave, people, seed

from treepos.adapters.github_api.githubkit_api.org_members import OrgMembersClient
from treepos.adapters.github_api.org_members import OrgMembersReader, OrgMembersWriter
from treepos.github.org_member.model import OrgMember
from treepos.github.org_member.operations import OrgMemberOperation
from treepos.ports.github import Reader, Writer

pytestmark = MEMBER_MARKS


@pytest.fixture(scope="module")
def member_out_after() -> Iterator[None]:
    """The spare account out of the org once the module's tests are done, whether they passed or
    not; between them, each test's `seed` makes its membership what the test wants."""
    yield
    leave(ORG or "unset")


class TestSandboxOrgMembers(SettlesInSandbox, OrgMembersContract):
    org = ORG or "unset"

    @pytest.fixture(autouse=True)
    def two_people(self, member_out_after: None) -> None:
        them = people()
        self.alice = self.carol = them.member.id
        self.owner = them.owner.id

    def make(
        self, members: Iterable[OrgMember]
    ) -> tuple[Reader[OrgMember], Writer[OrgMemberOperation]]:
        seeded = list(members)
        seed(self.org, seeded)
        api = OrgMembersClient(sandbox()[0])
        owner_seeded = any(m.account == self.owner for m in seeded)
        reader = _Leaving(OrgMembersReader(api), set() if owner_seeded else {str(self.owner)})
        self.reads(reader, *seeded)
        return reader, OrgMembersWriter(api)


class _Leaving:
    """A reader leaving out these accounts, which the org holds whatever a test seeds."""

    def __init__(self, reader: Reader[OrgMember], left_out: set[str]) -> None:
        self._reader, self._left_out = reader, left_out

    def read(self, org: str) -> Mapping[str, OrgMember]:
        return {k: m for k, m in self._reader.read(org).items() if k not in self._left_out}
