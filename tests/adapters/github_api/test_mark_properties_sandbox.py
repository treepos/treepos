"""The GitHub adapter's mark properties against a sandbox org: the mark properties contract, as
GitHub itself keeps it.

It runs only where `tests/support/sandbox.py` finds a sandbox org and a token that may administer
its repos and custom properties. Each test starts by deleting every repo in the org, and every
custom property definition it doesn't want, treepos's or not, waiting until each is gone. It's
marked `sandbox`, and skipped wherever the sandbox is unset, as in CI's checks; the nightly
sandbox workflow sets it.
"""

from collections.abc import Iterable

from tests.contracts.mark_properties import MarkPropertiesContract
from tests.support.sandbox import MARKS, ORG, SettlesInSandbox, define_only, sandbox

from treepos.adapters.github_api.githubkit_api.mark_properties import MarkPropertiesClient
from treepos.adapters.github_api.mark_properties import MarkPropertiesReader, MarkPropertiesWriter
from treepos.github.mark_properties.model import Definition, MarkProperties
from treepos.github.mark_properties.operations import MarkPropertiesOperation
from treepos.ports.github import Reader, Writer

pytestmark = MARKS


class TestSandboxMarkProperties(SettlesInSandbox, MarkPropertiesContract):
    org = ORG or "unset"

    def make(
        self, defined: Iterable[Definition]
    ) -> tuple[Reader[MarkProperties], Writer[MarkPropertiesOperation]]:
        transport, github = sandbox()
        define_only(transport, github, self.org, defined)
        api = MarkPropertiesClient(transport)
        return MarkPropertiesReader(api), MarkPropertiesWriter(api)
