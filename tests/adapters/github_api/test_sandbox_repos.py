"""The GitHub adapter against a sandbox org: the repos, mark properties and organizations
contracts, as GitHub itself keeps them.

It runs only where `tests/support/sandbox.py` finds a sandbox org and a token that may administer
its repos and custom properties. Each repos and mark properties test starts by deleting every repo
in the org, and waiting until GitHub lists none, and every custom property definition it doesn't
want, treepos's or not, waiting until each is gone; each repos test waits for each repo it makes to
accept a change, and for GitHub to take, and then show, an archive or a restore of one it just
made. Each repos and organizations test starts by giving the org GitHub's settings for a new one, as
what a repo has can follow from its org's, and leaves the org as it ends. It's marked `sandbox`, and
skipped wherever the sandbox is unset, as in CI's checks; the nightly sandbox workflow sets it.
"""

from collections.abc import Callable, Iterable, Mapping
from functools import partial
from typing import Any

from githubkit import GitHub
from githubkit.exception import RequestFailed
from tests.contracts.mark_properties import MarkPropertiesContract
from tests.contracts.organizations import OrganizationsContract
from tests.contracts.repos import MARKS as MARKS_OF_API
from tests.contracts.repos import ReposContract, tree_manages
from tests.support.sandbox import (
    MARKS,
    ORG,
    SETTLES_WITHIN,
    SettlesInSandbox,
    clear_repos,
    eventually,
    once_settled,
    refuse_unless_sandbox,
    sandbox,
)

from treepos.adapters.github_api.api.errors import ApiError
from treepos.adapters.github_api.api.organization import OrgData
from treepos.adapters.github_api.githubkit_api.mark_properties import MarkPropertiesClient
from treepos.adapters.github_api.githubkit_api.organization import OrgClient
from treepos.adapters.github_api.githubkit_api.repos import ReposClient
from treepos.adapters.github_api.githubkit_api.transport import Transport
from treepos.adapters.github_api.mark_properties import MarkPropertiesReader, MarkPropertiesWriter
from treepos.adapters.github_api.organization import OrgReader, OrgWriter
from treepos.adapters.github_api.repos import ReposReader, ReposWriter
from treepos.adapters.memory_github.store import NEW_ORG
from treepos.github.mark_properties.definitions import DEFINITIONS, Definition
from treepos.github.mark_properties.model import MarkProperties
from treepos.github.mark_properties.operations import MarkPropertiesOperation
from treepos.github.organization.diff import diff
from treepos.github.organization.model import ADDRESS
from treepos.github.organization.operations import OrgOperation, UpdateOrg
from treepos.github.organization.provider import PRIVATE
from treepos.github.organization.settings import org_as_read
from treepos.github.repository.model import Repo
from treepos.github.repository.operations import (
    ArchiveRepo,
    CreateRepo,
    RepoOperation,
    RestoreRepo,
    UpdateRepo,
)
from treepos.ports.github import Reader, Writer, WriteRefused

pytestmark = MARKS


def define_only(transport: Transport, github: GitHub[Any], org: str, names: Iterable[str]) -> None:
    """The org defining exactly these custom properties: treepos's as `DEFINITIONS` says, any
    other as a string. Its repos go first, as a repo can hold a property up (`_undefine`)."""
    refuse_unless_sandbox(org)
    clear_repos(transport, github, org)
    api = MarkPropertiesClient(transport)
    wanted = set(names)
    for each in api.property_definitions(org):
        if each.name not in wanted:
            _undefine(api, github, org, each.name)
    ours = {d.name: d for d in DEFINITIONS}
    definitions = tuple(ours.get(name, Definition(name, "string")) for name in sorted(wanted))
    if definitions:
        api.define_properties(org, definitions)


def settings_as_new(api: OrgClient, org: str) -> None:
    """The org with GitHub's settings for a new one, but for its billing email, which is a
    person's, whatever a test or a run cut short left there."""
    refuse_unless_sandbox(org)
    new = org_as_read(None, {k: v for k, v in NEW_ORG.items() if k not in PRIVATE})
    reader, writer = OrgReader(api), OrgWriter(_Settling(api))

    def differences() -> tuple[OrgOperation, ...]:
        return diff(new, reader.read(org)[ADDRESS])

    for operation in differences():
        writer.run(org, operation)
    if left := eventually(differences, lambda left: not left):
        raise AssertionError(f"{org}'s settings never showed as a new org's: {left}")


def _undefine(api: MarkPropertiesClient, github: GitHub[Any], org: str, name: str) -> None:
    """A custom property no longer defined. GitHub can answer 500 while a repo holds the property
    up, and take it away once the repo is gone, with no second delete, and go on answering 500 for
    minutes meanwhile, as sandbox runs found; so the org's list is read after each delete, and
    until it's gone from there, the delete is made again, taking a 5xx or 404 in stride."""

    def gone() -> bool:
        try:
            github.rest.orgs.custom_properties_for_repos_delete_organization_definition(org, name)
        except RequestFailed as failed:
            if failed.response.status_code != 404 and failed.response.status_code < 500:
                raise
        try:
            return name not in {d.name for d in api.property_definitions(org)}
        except ApiError as error:
            if error.status is None or error.status < 500:
                raise
            return False

    if not eventually(gone, bool):
        raise AssertionError(f"{org}'s property {name} is still defined {SETTLES_WITHIN}s on")


class TestSandboxRepos(SettlesInSandbox, ReposContract):
    org = ORG or "unset"

    def make(
        self, repos: Iterable[Repo], *, marked: bool = True
    ) -> tuple[Reader[Repo], Writer[RepoOperation]]:
        transport, github = sandbox()
        settings_as_new(OrgClient(transport), self.org)
        define_only(transport, github, self.org, [d.name for d in DEFINITIONS] if marked else [])
        api = ReposClient(transport)
        writer = ReposWriter(api)
        for repo in repos:
            writer.run(self.org, CreateRepo(repo))
            # GitHub refuses a change to a repo made moments ago, so each is waited for.
            if repo.archived:
                archive = partial(api.update_repo, self.org, repo.name, {"archived": True})
                _archive_settled(api, self.org, repo.name, archive, archived=True)
                continue
            settled = {"visibility": repo.visibility}
            try:
                once_settled(partial(api.update_repo, self.org, repo.name, settled))
            except ApiError as error:
                raise AssertionError(f"repo {repo.name} never settled: {error}") from error
        return _ReadingAfresh(api), _ArchiveSettling(writer, api)

    def test_a_repo_read_by_its_name_holds_its_id_and_the_marks_it_was_made_with(self) -> None:
        reader, _ = self.make([Repo("api", marks=MARKS_OF_API)])
        api = ReposClient(sandbox()[0])
        alone, sent = api.repo(self.org, "api"), MARKS_OF_API.values()
        assert alone.properties is not None
        assert {k: alone.properties.get(k) for k in sent} == sent

        def listed() -> None:
            assert self.by_name(reader)["api"].id == alone.id

        self.settled(listed)


class _ReadingAfresh:
    """The repos reader, each read by a new one: a reader keeps what it read of a repo alone until
    the repo is written, so one that read it before a write showed would never see it show."""

    def __init__(self, api: ReposClient) -> None:
        self._api = api

    def read(self, org: str) -> Mapping[str, Repo]:
        return ReposReader(self._api, tree_manages).read(org)


def _archive_settled(
    api: ReposClient, org: str, name: str, write: Callable[[], None], *, archived: bool
) -> None:
    """`write`, an archive or a restore of repo `name`, made until GitHub takes it, and then waited
    for until GitHub lists the repo as `archived` says. Moments after a repo is made GitHub refuses
    either with a bare 422, which the client's policy doesn't try again (`retrying.py` says why),
    or a 5xx, which can outlast it, and it takes one before it shows it, as sandbox runs found."""
    if not eventually(partial(_took, write), bool):
        write()  # once more, for GitHub's own refusal
    if not eventually(partial(_listed_as, api, org, name, archived), bool):
        raise AssertionError(f"repo {name} in {org} never showed as archived={archived}")


def _took(write: Callable[[], None]) -> bool:
    """Whether GitHub took `write`, a 422 or a 5xx being a refusal it may yet take back."""
    try:
        write()
    except (ApiError, WriteRefused) as error:
        cause = error.__cause__ if isinstance(error, WriteRefused) else error
        status = cause.status if isinstance(cause, ApiError) else None
        if status is None or (status != 422 and status < 500):
            raise
        return False
    return True


def _listed_as(api: ReposClient, org: str, name: str, archived: bool) -> bool:
    """Whether GitHub lists repo `name` as `archived` says; not yet where it answers a 5xx."""
    try:
        listed = api.repos(org)
    except ApiError as error:
        if error.status is None or error.status < 500:
            raise
        return False
    return any(repo.name == name and repo.archived == archived for repo in listed)


class _ArchiveSettling:
    """The repos writer, each archive and restore made through `_archive_settled`, as the contract
    archives and restores repos it just made."""

    def __init__(self, writer: ReposWriter, api: ReposClient) -> None:
        self._writer, self._api = writer, api

    def run(self, org: str, operation: RepoOperation) -> None:
        if isinstance(operation, ArchiveRepo | RestoreRepo):
            write = partial(self._writer.run, org, operation)
            archived = isinstance(operation, ArchiveRepo)
            _archive_settled(self._api, org, operation.name, write, archived=archived)
            return
        self._writer.run(org, operation)


def test_a_private_repo_is_made_forkable_where_its_org_lets_private_repos_be_forked() -> None:
    org = ORG or "unset"
    reader, writer = TestSandboxRepos().make([Repo("api", marks=MARKS_OF_API)])
    OrgWriter(_Settling(OrgClient(sandbox()[0]))).run(
        org, UpdateOrg({"members_can_fork_private_repositories": True}, {})
    )
    for wanted in (False, True):  # both, so one of them is a change

        def takes(wanted: bool = wanted) -> None:
            """The write too, as GitHub shows the org's policy before it holds repos to it."""
            try:
                writer.run(org, UpdateRepo("api", changes={"allow_forking": wanted}, expect={}))
            except WriteRefused as refused:
                raise AssertionError(str(refused)) from refused
            assert TestSandboxRepos().by_name(reader)["api"].provider.allow_forking is wanted

        TestSandboxRepos().settled(takes)


class TestSandboxMarkProperties(SettlesInSandbox, MarkPropertiesContract):
    org = ORG or "unset"

    def make(
        self, defined: frozenset[str]
    ) -> tuple[Reader[MarkProperties], Writer[MarkPropertiesOperation]]:
        transport, github = sandbox()
        define_only(transport, github, self.org, defined)
        api = MarkPropertiesClient(transport)
        return MarkPropertiesReader(api), MarkPropertiesWriter(api)


class TestSandboxOrganizations(SettlesInSandbox, OrganizationsContract):
    org = ORG or "unset"

    def make(self) -> tuple[OrgReader, OrgWriter]:
        api = OrgClient(sandbox()[0])
        settings_as_new(api, self.org)
        return OrgReader(api), OrgWriter(_Settling(api))


class _Settling:
    """The adapter's client, an org update tried again while GitHub answers that another is still
    being made (409), as the tests make several in a row; a refusal (422) is never tried again."""

    def __init__(self, api: OrgClient) -> None:
        self._api = api

    def org(self, org: str) -> OrgData:
        return self._api.org(org)

    def update_org(self, org: str, changes: Mapping[str, object]) -> None:
        once_settled(partial(self._api.update_org, org, changes), busy=(409,))
