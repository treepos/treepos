"""The GitHub adapter against a sandbox org: the repos, mark properties and organizations
contracts, as GitHub itself keeps them.

It runs only where `tests/support/sandbox.py` finds a sandbox org and a token that may administer
its repos and custom properties. Each repos and mark properties test starts by deleting every repo
in the org, and waiting until GitHub lists none, and every custom property definition it doesn't
want, treepos's or not; each repos test waits for each repo it makes to accept a change. It's
marked `sandbox`, and skipped wherever the sandbox is unset, as in CI's checks; the
nightly sandbox workflow sets it.
"""

from collections.abc import Iterable, Mapping
from functools import partial
from typing import Any

import pytest
from githubkit import GitHub
from githubkit.exception import RequestFailed
from tests.contracts.mark_properties import MarkPropertiesContract
from tests.contracts.organizations import OrganizationsContract
from tests.contracts.repos import PLACING, ReposContract
from tests.support.sandbox import (
    MARKS,
    ORG,
    clear_repos,
    once_settled,
    refuse_unless_sandbox,
    retried,
    sandbox,
)

from treepos.adapters.github_api.api import ApiError, OrgData
from treepos.adapters.github_api.githubkit_api import GithubkitApi
from treepos.adapters.github_api.mark_properties import MarkPropertiesReader, MarkPropertiesWriter
from treepos.adapters.github_api.organization import OrgReader, OrgWriter
from treepos.adapters.github_api.repos import ReposReader, ReposWriter
from treepos.github.mark_properties.definitions import DEFINITIONS, Definition
from treepos.github.mark_properties.model import MarkProperties
from treepos.github.mark_properties.operations import MarkPropertiesOperation
from treepos.github.repository.model import Repo
from treepos.github.repository.operations import CreateRepo, RepoOperation
from treepos.ports.github import Reader, Writer

pytestmark = MARKS


def define_only(api: GithubkitApi, github: GitHub[Any], org: str, names: Iterable[str]) -> None:
    """The org defining exactly these custom properties: treepos's as `DEFINITIONS` says, any
    other as a string. Its repos go first, since GitHub won't take away a property a repo holds a
    value of, as a sandbox run found."""
    refuse_unless_sandbox(org)
    clear_repos(api, github, org)
    wanted = set(names)
    for each in api.property_definitions(org):
        if each.name not in wanted:
            retried(partial(_undefine, github, org, each.name))
    ours = {d.name: d for d in DEFINITIONS}
    definitions = tuple(ours.get(name, Definition(name, "string")) for name in sorted(wanted))
    if definitions:
        api.define_properties(org, definitions)


def _undefine(github: GitHub[Any], org: str, name: str) -> None:
    """A custom property no longer defined, as a 404 says, after a 500 retried took it away too."""
    try:
        github.rest.orgs.custom_properties_for_repos_delete_organization_definition(org, name)
    except RequestFailed as failed:
        if failed.response.status_code != 404:
            raise


class TestSandboxRepos(ReposContract):
    org = ORG or "unset"

    def make(
        self, repos: Iterable[Repo], *, marked: bool = True
    ) -> tuple[Reader[Repo], Writer[RepoOperation]]:
        api, github = sandbox()
        define_only(api, github, self.org, [d.name for d in DEFINITIONS] if marked else [])
        writer = ReposWriter(api)
        for repo in repos:
            writer.run(self.org, CreateRepo(repo))
            # GitHub refuses a change to a repo made moments ago, so each is waited for.
            settled = {"archived": True} if repo.archived else {"visibility": repo.visibility}
            try:
                once_settled(partial(api.update_repo, self.org, repo.name, settled))
            except ApiError as error:
                raise AssertionError(f"repo {repo.name} never settled: {error}") from error
        return ReposReader(api, PLACING), writer

    def test_repos_marked_where_the_org_doesnt_define_the_marks_are_a_read_error(self) -> None:
        pytest.skip("GitHub holds no value of a property the org doesn't define")


class TestSandboxMarkProperties(MarkPropertiesContract):
    org = ORG or "unset"

    def make(
        self, defined: frozenset[str]
    ) -> tuple[Reader[MarkProperties], Writer[MarkPropertiesOperation]]:
        api, github = sandbox()
        define_only(api, github, self.org, defined)
        return MarkPropertiesReader(api), MarkPropertiesWriter(api)


class TestSandboxOrganizations(OrganizationsContract):
    org = ORG or "unset"

    def make(self) -> tuple[OrgReader, OrgWriter]:
        api, _ = sandbox()
        return OrgReader(api), OrgWriter(_Settling(api))


class _Settling:
    """The adapter's client, an org update tried again while GitHub answers that another is still
    being made (409), as the tests make several in a row; a refusal (422) is never tried again."""

    def __init__(self, api: GithubkitApi) -> None:
        self._api = api

    def org(self, org: str) -> OrgData:
        return self._api.org(org)

    def update_org(self, org: str, changes: Mapping[str, object]) -> None:
        once_settled(partial(self._api.update_org, org, changes), busy=(409,))
