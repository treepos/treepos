"""A source read from GitHub, against the source contract, through a client protocol answering
from the files it's given, and what it refuses."""

from collections.abc import Mapping

import pytest
from tests.contracts.source import MAIN, SourceContract
from tests.support.api_errors import bad_gateway, not_found, unprocessable
from tests.support.github_data import SHA

from treepos.adapters.github_api.api.errors import ApiError
from treepos.adapters.github_api.api.source import FileData
from treepos.adapters.github_api.source import GitHubSource
from treepos.core.files import Branch, Checkout, Commit, FileAt
from treepos.ports.source import Source, SourceError


class Recorded:
    """A client protocol answering each file it holds, by owner, repo, ref and path, and 404 for
    anything else, as GitHub does; each repo with branches `main`, its default, and `dev`, the
    commits in `on_main` and `on_dev` behind those and every other diverged; recording each call."""

    def __init__(
        self,
        files: Mapping[tuple[str, str, str, str], FileData],
        *,
        on_main: frozenset[str] = frozenset(),
    ) -> None:
        self.files, self.calls = dict(files), list[tuple[str, str, str, str]]()
        self.on_main, self.compared = on_main, list[tuple[str, str]]()

        self.on_dev: frozenset[str] = frozenset()
        self.listed = 0
        self.no_repo: ApiError | None = None  # what GitHub answers for any repo, if not one

    def default_branch(self, owner: str, repo: str) -> str:
        if self.no_repo is not None:
            raise self.no_repo
        return "main"

    def branches(self, owner: str, repo: str) -> list[str]:
        self.listed += 1
        return ["dev", "main"]

    def compare(self, owner: str, repo: str, base: str, head: str) -> str:
        self.compared.append((base, head))
        on = self.on_main if base == "main" else self.on_dev
        return "behind" if head in on else "diverged"

    def file(self, owner: str, repo: str, path: str, *, ref: str) -> FileData:
        self.calls.append((owner, repo, ref, path))
        if (owner, repo, ref, path) not in self.files:
            raise not_found()
        return self.files[(owner, repo, ref, path)]


def _ref(at: FileAt) -> str:
    return at.revision.sha if isinstance(at.revision, Commit) else f"refs/heads/{at.revision.name}"


class TestGitHubSource(SourceContract):
    def make(self, files: Mapping[FileAt, str]) -> Source:
        held = {
            ("acme", at.repo, _ref(at), at.path): FileData("file", text.encode("utf-8"))
            for at, text in files.items()
        }
        pinned = frozenset(at.revision.sha for at in files if isinstance(at.revision, Commit))
        return GitHubSource(Recorded(held, on_main=pinned), "acme")


def test_a_repo_named_alone_is_the_trees_orgs_and_one_named_with_its_owner_is_that_owners() -> None:
    api = Recorded({})
    source = GitHubSource(api, "acme")
    for repo in ("org-tree", "shared/org-tree"):
        with pytest.raises(SourceError):
            source.read(FileAt(repo, MAIN.revision, MAIN.path))
    assert [call[:2] for call in api.calls] == [("acme", "org-tree"), ("shared", "org-tree")]


TEXT = b"a: 1\n"


def test_a_branch_is_read_by_its_full_name_and_a_commit_by_its_sha() -> None:
    api = Recorded({}, on_main=frozenset({SHA}))
    source = GitHubSource(api, "acme")
    for revision in (Branch("main"), Commit(SHA)):
        with pytest.raises(SourceError):
            source.read(FileAt("org-tree", revision, MAIN.path))
    assert [call[2] for call in api.calls] == ["refs/heads/main", SHA]


def test_a_commit_on_no_branch_of_its_repo_is_refused_before_its_file_is_read() -> None:
    api = Recorded({("acme", MAIN.repo, SHA, MAIN.path): FileData("file", TEXT)})
    with pytest.raises(SourceError, match="on no branch of acme/org-tree, only in its fork"):
        GitHubSource(api, "acme").read(FileAt(MAIN.repo, Commit(SHA), MAIN.path))
    assert api.calls == []
    assert api.compared == [("main", SHA), ("dev", SHA)]  # the default branch first


def test_a_commit_on_the_default_branch_needs_no_other_listed() -> None:
    files = {("acme", MAIN.repo, SHA, MAIN.path): FileData("file", TEXT)}
    api = Recorded(files, on_main=frozenset({SHA}))
    assert GitHubSource(api, "acme").read(FileAt(MAIN.repo, Commit(SHA), MAIN.path))
    assert (api.compared, api.listed) == ([("main", SHA)], 0)


def test_a_commit_on_another_branch_is_found_there() -> None:
    files = {("acme", MAIN.repo, SHA, MAIN.path): FileData("file", TEXT)}
    api = Recorded(files)
    api.on_dev = frozenset({SHA})
    assert GitHubSource(api, "acme").read(FileAt(MAIN.repo, Commit(SHA), MAIN.path))
    assert api.compared == [("main", SHA), ("dev", SHA)]


def test_a_commit_is_checked_once_for_its_repo_however_many_files_are_read_at_it() -> None:
    files = {
        ("acme", MAIN.repo, SHA, path): FileData("file", TEXT) for path in ("a.yaml", "b.yaml")
    }
    api = Recorded(files, on_main=frozenset({SHA}))
    source = GitHubSource(api, "acme")
    for path in ("a.yaml", "b.yaml"):
        assert source.read(FileAt(MAIN.repo, Commit(SHA), path)) == TEXT.decode()
    assert len(api.compared) == 1  # checked once, on the default branch


@pytest.mark.parametrize(
    "refusal",
    [not_found(), unprocessable("Validation Failed")],
    ids=["unknown commit", "no history in common"],
)
def test_a_branch_github_cant_compare_with_isnt_one_the_commit_is_on(refusal: ApiError) -> None:
    class Orphaned(Recorded):  # `main` with no history in common with the commit
        def compare(self, owner: str, repo: str, base: str, head: str) -> str:
            if base == "main":
                raise refusal
            return super().compare(owner, repo, base, head)

    files = {("acme", MAIN.repo, SHA, MAIN.path): FileData("file", TEXT)}
    on_dev = Orphaned(files)
    on_dev.on_dev = frozenset({SHA})
    assert GitHubSource(on_dev, "acme").read(FileAt(MAIN.repo, Commit(SHA), MAIN.path))
    with pytest.raises(SourceError, match="on no branch"):
        GitHubSource(Orphaned(files), "acme").read(FileAt(MAIN.repo, Commit(SHA), MAIN.path))


@pytest.mark.parametrize("revision", [Branch("main"), Commit(SHA)], ids=["branch", "commit"])
def test_a_repo_that_isnt_there_is_an_error_that_says_how_to_make_one_with_a_file(
    revision: Branch | Commit,
) -> None:
    api = Recorded({})
    api.no_repo = not_found()
    with pytest.raises(SourceError) as error:
        GitHubSource(api, "acme").read(FileAt("data", revision, ".treepos/base.yaml"))
    assert str(error.value) == (
        "repo acme/data doesn't exist, or the credential can't read it. If this tree is to make it,"
        " first apply its entry without this ref, then add .treepos/base.yaml to the new repo, then"
        " put the ref back"
    )


def test_another_owners_repo_that_isnt_there_isnt_one_the_tree_could_make() -> None:
    api = Recorded({})
    api.no_repo = not_found()
    with pytest.raises(SourceError, match=r"repo shared/data doesn't exist, .* can't read it$"):
        GitHubSource(api, "acme").read(FileAt("shared/data", MAIN.revision, MAIN.path))


@pytest.mark.parametrize(
    ("revision", "what"), [(Branch("main"), "its branch or its file"), (Commit(SHA), "its file")]
)
def test_a_file_missing_from_a_repo_thats_there_doesnt_blame_the_repo(
    revision: Branch | Commit, what: str
) -> None:
    api = Recorded({}, on_main=frozenset({SHA}))
    with pytest.raises(SourceError, match=rf"doesn't exist: {what}$"):
        GitHubSource(api, "acme").read(FileAt(MAIN.repo, revision, MAIN.path))


def test_a_repo_that_cant_be_asked_about_isnt_said_to_be_missing() -> None:
    api = Recorded({})
    api.no_repo = bad_gateway()
    with pytest.raises(SourceError, match="whether its repo is there can't be read: "):
        GitHubSource(api, "acme").read(MAIN)


def test_a_repo_with_no_branches_has_no_commit_on_one() -> None:
    class Bare(Recorded):
        def branches(self, owner: str, repo: str) -> list[str]:
            return []

    with pytest.raises(SourceError, match="on no branch"):
        GitHubSource(Bare({}), "acme").read(FileAt(MAIN.repo, Commit(SHA), MAIN.path))


def test_a_commit_that_cant_be_checked_is_a_source_error_saying_why() -> None:
    class Failing(Recorded):
        def branches(self, owner: str, repo: str) -> list[str]:
            raise bad_gateway()

    with pytest.raises(SourceError, match=r"can't be checked to be on a branch: .*502"):
        GitHubSource(Failing({}), "acme").read(FileAt(MAIN.repo, Commit(SHA), MAIN.path))


def test_a_working_copy_is_never_read_from_github() -> None:
    api = Recorded({})
    with pytest.raises(SourceError, match="working copy"):
        GitHubSource(api, "acme").read(FileAt("acme-runner", Checkout(), "org.yaml"))
    assert api.calls == []


@pytest.mark.parametrize(
    ("found", "says"),
    [
        (FileData("dir", None), "is a dir, not a file"),
        (FileData("symlink", None), "is a symlink, not a file"),
        (FileData("submodule", None), "is a submodule, not a file"),
        (FileData("file", None), "over GitHub's 1 MB"),
        (FileData("file", b"\xff\xfe"), "isn't UTF-8"),
    ],
    ids=["folder", "symlink", "submodule", "too big", "not UTF-8"],
)
def test_only_a_file_github_sends_as_utf8_is_read(found: FileData, says: str) -> None:
    source = GitHubSource(
        Recorded({("acme", MAIN.repo, "refs/heads/main", MAIN.path): found}), "acme"
    )
    with pytest.raises(SourceError, match=says):
        source.read(MAIN)


def test_a_call_that_fails_otherwise_is_a_source_error_saying_why() -> None:
    class Failing(Recorded):
        def file(self, owner: str, repo: str, path: str, *, ref: str) -> FileData:
            raise bad_gateway()

    with pytest.raises(SourceError, match="502"):
        GitHubSource(Failing({}), "acme").read(MAIN)
