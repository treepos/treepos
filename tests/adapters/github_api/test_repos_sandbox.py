"""The GitHub adapter's repos against a sandbox org: the repos contract, as GitHub itself keeps it.

It runs only where `tests/support/sandbox.py` finds a sandbox org and a token that may administer
its repos and custom properties. Each test starts by giving the org GitHub's settings for a new
one, as what a repo has can follow from its org's, and deleting every repo in it and every custom
property definition the test doesn't want, waiting until each is gone. It waits for each repo it
makes to accept a change, and for GitHub to take, and then show, an archive or a restore of one it
just made. It's marked `sandbox`, and skipped wherever the sandbox is unset, as in CI's checks; the
nightly sandbox workflow sets it.

It also shows GitHub holds the form treepos checks a repo's name and topics to
(`github/repository/repo_name.py`, `topic.py`, and the most topics, in `model.py`): it makes each
value treepos takes at the edge of the form, and each it refuses GitHub refuses, or doesn't keep as
sent. Those tests delete every repo again after, whether they pass or not.
"""

from collections.abc import Callable, Iterable, Iterator, Mapping
from functools import partial

import pytest
from tests.contracts.repos import MARKS as MARKS_OF_API
from tests.contracts.repos import ReposContract, tree_manages
from tests.support.sandbox import (
    MARKS,
    ORG,
    OrgUpdatesSettling,
    SettlesInSandbox,
    clear_repos,
    define_only,
    eventually,
    once_settled,
    refused,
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
from treepos.github.repository.model import MOST_TOPICS, Repo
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


@pytest.fixture
def no_repos() -> Iterator[None]:
    """The org with no repos, before the test and after it, whether it passed or not."""
    transport, github = sandbox()
    clear_repos(transport, github, ORG or "unset")
    yield
    clear_repos(transport, github, ORG or "unset")


def _names(api: ReposClient) -> list[str]:
    return [repo.name for repo in api.repos(ORG or "unset")]


LONGEST_NAME = ("Az09.-_" * 15)[:100]


@pytest.mark.unverified
@pytest.mark.parametrize(
    "name",
    [LONGEST_NAME, "-", "_", ".a", "...", "api.github"],
    ids=[
        "the longest, of every character",
        "a hyphen",
        "an underscore",
        "starting with a dot",
        "three dots",
        "with .git, but not at the end",
    ],
)
@pytest.mark.usefixtures("no_repos")
def test_github_makes_a_repo_under_each_name_treepos_takes(name: str) -> None:
    api = ReposClient(sandbox()[0])
    ReposWriter(api).run(ORG or "unset", CreateRepo(Repo(name)))
    assert eventually(partial(_names, api), bool) == [name]


@pytest.mark.unverified
@pytest.mark.parametrize(
    "name",
    ["", "a" * 101, "a b", "café", "a*b", "a/b", ".", "..", "api.git", "API.Git"],
    ids=[
        "empty",
        "one too long",
        "a space",
        "a letter that isn't ascii",
        "an asterisk",
        "a slash",
        "a dot",
        "two dots",
        "ending .git",
        "ending .git in another case",
    ],
)
@pytest.mark.usefixtures("no_repos")
def test_github_refuses_or_renames_a_repo_name_treepos_refuses(name: str) -> None:
    api = ReposClient(sandbox()[0])
    if refused(partial(ReposWriter(api).run, ORG or "unset", CreateRepo(Repo(name)))):
        return
    made = eventually(partial(_names, api), bool)
    assert made, f"GitHub took repo {name!r} but never listed it"
    assert name not in made


def _topics_kept(sent: tuple[str, ...]) -> frozenset[str] | None:
    """The topics GitHub holds once a repo with others is given `sent` and shows it; none where
    GitHub refuses them."""
    org, repos = ORG or "unset", TestSandboxRepos()
    reader, writer = repos.make([Repo("api", topics=("before",))])
    repos.settled(lambda: _assert_topics(repos.by_name(reader)["api"].topics, {"before"}))
    if refused(partial(writer.run, org, UpdateRepo("api", changes={"topics": sent}, expect={}))):
        return None
    kept: list[frozenset[str]] = []

    def shows() -> None:
        """The repo's topics once its first is gone, so the write showed, whatever GitHub kept."""
        topics = frozenset(repos.by_name(reader)["api"].topics)
        assert "before" not in topics
        kept.append(topics)

    repos.settled(shows)
    return kept[-1]


def _assert_topics(topics: Iterable[str], wanted: set[str]) -> None:
    assert set(topics) == wanted


@pytest.mark.parametrize(
    "sent",
    [
        ("0" + "-a1" * 16 + "b",),
        ("a",),
        ("7",),
        pytest.param(("a-",), marks=pytest.mark.unverified),
        pytest.param(("a--b",), marks=pytest.mark.unverified),
        tuple(f"topic-{n}" for n in range(MOST_TOPICS)),
    ],
    ids=[
        "the longest, starting with a digit",
        "a letter",
        "a digit",
        "ending with a hyphen",
        "two hyphens together",
        "as many as a repo has",
    ],
)
@pytest.mark.usefixtures("no_repos")
def test_github_keeps_the_topics_treepos_takes(sent: tuple[str, ...]) -> None:
    kept = _topics_kept(sent)
    assert kept is not None, f"GitHub refused topics {sent}"
    assert kept == frozenset(sent)


@pytest.mark.parametrize(
    "sent",
    [
        ("",),
        ("a" * 51,),
        ("Config",),
        ("-config",),
        ("a_b",),
        ("a.b",),
        ("a b",),
        ("café",),
        tuple(f"topic-{n}" for n in range(MOST_TOPICS + 1)),
    ],
    ids=[
        "empty",
        "one too long",
        "a capital",
        "starting with a hyphen",
        "an underscore",
        "a dot",
        "a space",
        "a letter that isn't ascii",
        "one more than a repo has",
    ],
)
@pytest.mark.usefixtures("no_repos")
def test_github_refuses_or_doesnt_keep_the_topics_treepos_refuses(sent: tuple[str, ...]) -> None:
    assert _topics_kept(sent) != frozenset(sent)
