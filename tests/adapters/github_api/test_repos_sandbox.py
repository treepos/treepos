"""The GitHub adapter's repos against a sandbox org: the repos contract, as GitHub itself keeps it.

It runs only where `tests/support/sandbox.py` finds a sandbox org and a token that may administer
its repos and custom properties. Each test starts by giving the org GitHub's settings for a new
one, as what a repo has can follow from its org's, and deleting every repo in it and every custom
property definition the test doesn't want, waiting until each is gone. It waits for each repo it
makes to accept a change, and for GitHub to take, and then show, an archive or a restore of one it
just made. It's marked `sandbox`, and skipped wherever the sandbox is unset, as in CI's checks; the
nightly sandbox workflow sets it.
"""

from collections.abc import Callable, Iterable, Mapping
from functools import partial

from tests.contracts.repos import MARKS as MARKS_OF_API
from tests.contracts.repos import ReposContract, tree_manages
from tests.support.sandbox import (
    MARKS,
    ORG,
    OrgUpdatesSettling,
    SettlesInSandbox,
    define_only,
    eventually,
    once_settled,
    sandbox,
    settings_as_new,
)

from treepos.adapters.github_api.api.errors import ApiError
from treepos.adapters.github_api.githubkit_api.organization import OrgClient
from treepos.adapters.github_api.githubkit_api.repos import ReposClient
from treepos.adapters.github_api.organization import OrgWriter
from treepos.adapters.github_api.repos import ReposReader, ReposWriter
from treepos.github.mark_properties.definitions import DEFINITIONS
from treepos.github.organization.operations import UpdateOrg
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
    OrgWriter(OrgUpdatesSettling(OrgClient(sandbox()[0]))).run(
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
