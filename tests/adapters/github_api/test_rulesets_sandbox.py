"""The GitHub adapter's rulesets against a sandbox org: the rulesets contract, as GitHub itself
keeps it.

It runs only where `tests/support/sandbox.py` finds a sandbox org and a token that may administer
its repos, their rulesets and its custom properties. Each test starts by deleting every repo in
the org, defining the custom properties a managed repo holds, and making the public repo `api`,
waiting until it takes a change. It's marked `sandbox`, and skipped wherever the sandbox is unset,
as in CI's checks; the nightly sandbox workflow sets it.

It also shows what GitHub does that the contract doesn't say: on GitHub Free a repo that isn't
public has no rulesets to list or make.
"""

from collections.abc import Iterable, Mapping
from functools import partial
from typing import Any

import pytest
from tests.contracts.repos import DEFINED, VALUES, tree_manages
from tests.contracts.repos import created as made
from tests.contracts.rulesets import MAIN, REPO, RulesetsContract, as_body, created
from tests.support.github_data import string_properties
from tests.support.sandbox import (
    MARKS,
    ORG,
    SettlesInSandbox,
    clear_repos,
    define_only,
    once_settled,
    sandbox,
)

from treepos.adapters.github_api.api.errors import ApiError
from treepos.adapters.github_api.githubkit_api.organization import OrgClient
from treepos.adapters.github_api.githubkit_api.repos import ReposClient
from treepos.adapters.github_api.githubkit_api.rulesets import RulesetsClient
from treepos.adapters.github_api.githubkit_api.transport import Transport
from treepos.adapters.github_api.repos import AloneReads, ReposReader, ReposWriter
from treepos.adapters.github_api.rulesets import RulesetsReader, RulesetsWriter
from treepos.github.organization.model import FREE
from treepos.github.repository.model import Repo, Visibility
from treepos.github.ruleset.model import Ruleset
from treepos.github.ruleset.operations import RulesetOperation
from treepos.ports.github import Reader, Writer, WriteRefused

pytestmark = MARKS


def with_repo(org: str, visibility: Visibility = "public") -> Transport:
    """The org with only the repo `api`, of `visibility`, settled; the transport over it."""
    transport, github = sandbox()
    clear_repos(transport, github, org)
    define_only(transport, github, org, string_properties(*DEFINED).values())
    api = ReposClient(transport)
    ReposWriter(api).run(org, made(Repo(REPO, visibility, properties=VALUES)))
    # GitHub refuses a change to a repo made moments ago, so it's waited for.
    try:
        once_settled(partial(api.update_repo, org, REPO, {"visibility": visibility}))
    except ApiError as error:
        raise AssertionError(f"repo {REPO} never settled: {error}") from error
    return transport


class TestSandboxRulesets(SettlesInSandbox, RulesetsContract):
    org = ORG or "unset"

    def make(self, rulesets: Iterable[Ruleset]) -> tuple[Reader[Ruleset], Writer[RulesetOperation]]:
        transport = with_repo(self.org)
        _, github = sandbox()
        for ruleset in rulesets:
            body: Any = as_body(ruleset)
            github.rest.repos.create_repo_ruleset(self.org, REPO, data=body)
        return _ReadingAfresh(transport), RulesetsWriter(
            RulesetsClient(transport), alone=AloneReads()
        )


class _ReadingAfresh:
    """The rulesets reader, each read by a new one: a reader keeps what it read of a repo until
    the repo is written, so one that read it before a write showed would never see it show."""

    def __init__(self, transport: Transport) -> None:
        self._t = transport

    def read(self, org: str) -> Mapping[str, Ruleset]:
        alone = AloneReads()
        repos = ReposReader(ReposClient(self._t), tree_manages, alone)
        rulesets = RulesetsReader(
            RulesetsClient(self._t), repos.read, tree_manages, self._plan, alone
        )
        return rulesets.read(org)

    def _plan(self, org: str) -> str | None:
        return OrgClient(self._t).org(org).plan


def test_on_github_free_a_repo_that_isnt_public_has_no_rulesets_to_list_or_make() -> None:
    org = ORG or "unset"
    transport, _ = sandbox()
    if OrgClient(transport).org(org).plan != FREE:
        pytest.skip(f"{org} isn't on GitHub Free")
    transport = with_repo(org, "private")
    api = RulesetsClient(transport)
    with pytest.raises(ApiError):
        api.rulesets(org, REPO)
    writer = RulesetsWriter(api, alone=AloneReads())
    with pytest.raises(WriteRefused):
        writer.run(org, created(MAIN))
