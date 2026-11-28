"""The GitHub adapter against a sandbox org: the repos and mark properties contracts, as GitHub
itself keeps them.

It runs only where `tests/support/sandbox.py` finds a sandbox org and a token that may administer
its repos and custom properties. Each repos test starts by deleting every repo in the org, and
waiting until GitHub lists none, and waits for each repo it makes to accept a change; each test,
by deleting every custom property definition it doesn't want, treepos's or not. It's marked
`sandbox`, and skipped wherever the sandbox is unset, CI included.
"""

from collections.abc import Iterable
from functools import partial
from typing import Any

import pytest
from githubkit import GitHub
from githubkit.exception import RequestFailed
from tests.contracts.mark_properties import MarkPropertiesContract
from tests.contracts.repos import PLACING, ReposContract
from tests.support.sandbox import (
    MARKS,
    ORG,
    SETTLES_WITHIN,
    eventually,
    once_settled,
    refuse_unless_sandbox,
    sandbox,
)

from treepos.adapters.github_api.api import ApiError
from treepos.adapters.github_api.githubkit_api import GithubkitApi
from treepos.adapters.github_api.mark_properties import MarkPropertiesReader, MarkPropertiesWriter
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
    other as a string."""
    refuse_unless_sandbox(org)
    wanted = set(names)
    orgs = github.rest.orgs
    for each in api.property_definitions(org):
        if each.name not in wanted:
            orgs.custom_properties_for_repos_delete_organization_definition(org, each.name)
    ours = {d.name: d for d in DEFINITIONS}
    definitions = tuple(ours.get(name, Definition(name, "string")) for name in sorted(wanted))
    if definitions:
        api.define_properties(org, definitions)


def clear_repos(api: GithubkitApi, github: GitHub[Any], org: str) -> None:
    """Every repo in `org` deleted, and waited for until none is listed."""
    refuse_unless_sandbox(org)
    for repo in api.repos(org):
        try:
            once_settled(partial(_delete, github, org, repo.name))
        except ApiError as error:
            raise AssertionError(f"repo {repo.name} in {org} can't be deleted: {error}") from error
    if eventually(lambda: api.repos(org), lambda left: not left):
        raise AssertionError(f"{org}'s repos are still listed {SETTLES_WITHIN}s after deletion")


def _delete(github: GitHub[Any], org: str, name: str) -> None:
    """A repo deleted, githubkit's failure as the adapter's, its status kept."""
    try:
        github.rest.repos.delete(org, name)
    except RequestFailed as failed:
        status = failed.response.status_code
        raise ApiError(
            f"GitHub answered {status}: {failed.response.text}", status=status
        ) from failed


class TestSandboxRepos(ReposContract):
    org = ORG or "unset"

    def make(
        self, repos: Iterable[Repo], *, marked: bool = True
    ) -> tuple[Reader[Repo], Writer[RepoOperation]]:
        api, github = sandbox()
        clear_repos(api, github, self.org)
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
