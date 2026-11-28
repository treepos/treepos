"""A source read from GitHub, against the source contract, through a client protocol answering
from the files it's given, and what it refuses."""

from collections.abc import Mapping

import pytest
from tests.contracts.source import MAIN, SourceContract

from treepos.adapters.github_api.api import ApiError, FileData
from treepos.adapters.github_api.source import GitHubSource
from treepos.core.files import Branch, Checkout, Commit, FileAt
from treepos.ports.source import Source, SourceError


class Recorded:
    """A client protocol answering each file it holds, by owner, repo, ref and path, and 404 for
    anything else, as GitHub does; recording each call."""

    def __init__(self, files: Mapping[tuple[str, str, str, str], FileData]) -> None:
        self.files, self.calls = dict(files), list[tuple[str, str, str, str]]()

    def file(self, owner: str, repo: str, path: str, *, ref: str) -> FileData:
        self.calls.append((owner, repo, ref, path))
        if (owner, repo, ref, path) not in self.files:
            raise ApiError("GitHub answered 404: Not Found", status=404)
        return self.files[(owner, repo, ref, path)]


def _ref(at: FileAt) -> str:
    return at.revision.sha if isinstance(at.revision, Commit) else f"refs/heads/{at.revision.name}"


class TestGitHubSource(SourceContract):
    def make(self, files: Mapping[FileAt, str]) -> Source:
        held = {
            ("acme", at.repo, _ref(at), at.path): FileData("file", text.encode("utf-8"))
            for at, text in files.items()
        }
        return GitHubSource(Recorded(held), "acme")


def test_a_repo_named_alone_is_the_trees_orgs_and_one_named_with_its_owner_is_that_owners() -> None:
    api = Recorded({})
    source = GitHubSource(api, "acme")
    for repo in ("org-tree", "shared/org-tree"):
        with pytest.raises(SourceError):
            source.read(FileAt(repo, MAIN.revision, MAIN.path))
    assert [call[:2] for call in api.calls] == [("acme", "org-tree"), ("shared", "org-tree")]


def test_a_branch_is_read_by_its_full_name_and_a_commit_by_its_sha() -> None:
    api = Recorded({})
    source = GitHubSource(api, "acme")
    sha = "3f9c2e1a4b5c6d7e8f9a0b1c2d3e4f5a6b7c8d9e"
    for revision in (Branch("main"), Commit(sha)):
        with pytest.raises(SourceError):
            source.read(FileAt("org-tree", revision, MAIN.path))
    assert [call[2] for call in api.calls] == ["refs/heads/main", sha]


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
    class Failing:
        def file(self, owner: str, repo: str, path: str, *, ref: str) -> FileData:
            raise ApiError("GitHub answered 502: Bad Gateway", status=502)

    with pytest.raises(SourceError, match="502"):
        GitHubSource(Failing(), "acme").read(MAIN)
