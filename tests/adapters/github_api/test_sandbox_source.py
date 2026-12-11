"""The GitHub source against a sandbox org: a file committed to a repo, read back at its branch and
at its commit, and a folder, a missing file and a missing repo refused.

It runs only where `tests/support/sandbox.py` finds a sandbox org and a token that may administer
its repos and write their contents (Contents: read and write), deleting every repo in the org
first. A branch is named to GitHub in full, so this is what confirms the contents API takes it,
and a commit is checked to be on a branch through the compare API, which this confirms too.
It's marked `sandbox`, and skipped wherever the sandbox is unset, as in CI's checks; the
nightly sandbox workflow sets it.
"""

import base64
from functools import partial
from typing import Any

import pytest
from githubkit import GitHub
from githubkit.exception import RequestFailed
from tests.support.sandbox import MARKS, ORG, clear_repos, eventually, once_settled, sandbox

from treepos.adapters.github_api.api.errors import ApiError
from treepos.adapters.github_api.githubkit_api.source import SourceClient
from treepos.adapters.github_api.source import GitHubSource
from treepos.core.files import Branch, Commit, FileAt
from treepos.ports.source import NoRepo, NotAFile, SourceError

pytestmark = MARKS

REPO = "source-read"
TEXT = "kind: team\nhandle: ops\nspec: {github: {name: ops}}\n"


def committed(github: GitHub[Any], org: str) -> tuple[str, str]:
    """`TEXT` committed to `teams/ops.yaml` in a new repo: its branch, and the commit's SHA."""
    made = github.rest.repos.create_in_org(org, name=REPO, private=True, auto_init=True).json()
    branch = made["default_branch"]
    answer = eventually(partial(_branch, github, org, branch), lambda said: said is None)
    if answer is not None:  # auto_init's commit never showed: say what GitHub last answered
        raise AssertionError(f"{REPO}'s {branch} never appeared: {answer}")
    content = base64.b64encode(TEXT.encode()).decode()
    answers: list[Any] = []

    def commit() -> None:  # GitHub refuses a write to a repo made moments ago, so it's retried
        try:
            answer = github.rest.repos.create_or_update_file_contents(
                org, REPO, "teams/ops.yaml", message="Add ops", content=content, branch=branch
            )
        except RequestFailed as failed:
            status = failed.response.status_code
            raise ApiError(f"GitHub answered {status}", status=status) from failed
        answers.append(answer.json())

    once_settled(commit)
    return branch, answers[-1]["commit"]["sha"]


def test_a_committed_file_is_read_at_its_branch_and_its_commit() -> None:
    org = ORG or "unset"
    transport, github = sandbox()
    clear_repos(transport, github, org)
    try:
        branch, sha = committed(github, org)
        source = GitHubSource(SourceClient(transport))
        for revision in (Branch(branch), Commit(sha)):
            at = FileAt(f"{org}/{REPO}", revision, "teams/ops.yaml")
            assert eventually(partial(_read, source, at), lambda text: text == TEXT) == TEXT
        with pytest.raises(NotAFile, match="is a dir"):
            source.read(FileAt(f"{org}/{REPO}", Branch(branch), "teams"))
        with pytest.raises(SourceError, match="doesn't exist") as missing:
            source.read(FileAt(f"{org}/{REPO}", Branch(branch), "teams/gone.yaml"))
        assert not isinstance(missing.value, NoRepo)  # its repo is there
        for revision in (Branch(branch), Commit(sha)):
            with pytest.raises(NoRepo, match=f"repo {org}/never-made doesn't exist"):
                source.read(FileAt(f"{org}/never-made", revision, "teams/ops.yaml"))
    finally:  # no repo is left to hold a custom property up (test_sandbox_repos's `_undefine`)
        clear_repos(transport, github, org)


def _branch(github: GitHub[Any], org: str, branch: str) -> str | None:
    """None once the branch is there; GitHub's answer until then, such as a 404 for a token
    without Contents: read."""
    try:
        github.rest.repos.get_branch(org, REPO, branch)
    except RequestFailed as failed:
        return f"GitHub answered {failed.response.status_code}: {failed.response.text}"
    return None


def _read(source: GitHubSource, at: FileAt) -> str | None:
    try:
        return source.read(at)
    except SourceError:
        return None
