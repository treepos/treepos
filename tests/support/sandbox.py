"""What every sandbox test shares: the org and token it runs with, the marks that skip it where
they're unset, a client that refuses an org not named as a sandbox, and waiting for GitHub to
finish what a write set off, and clearing the org's repos.

A sandbox test deletes what it finds in the org, so it refuses an org without `sandbox` in its
name, which a mistyped name of a real org won't have.
"""

import os
import time
from collections.abc import Callable
from functools import partial
from typing import Any

import pytest
from githubkit import GitHub
from githubkit.exception import RequestFailed

from treepos.adapters.github_api.api import ApiError
from treepos.adapters.github_api.githubkit_api import GithubkitApi, client

ORG = os.environ.get("TREEPOS_SANDBOX_ORG")
TOKEN = os.environ.get("TREEPOS_SANDBOX_TOKEN")
SETTLES_WITHIN = 30  # seconds GitHub is given to finish what a write set off

MARKS = [
    pytest.mark.sandbox,
    pytest.mark.skipif(not (ORG and TOKEN), reason="no sandbox org: set TREEPOS_SANDBOX_*"),
]


def sandbox() -> tuple[GithubkitApi, GitHub[Any]]:
    """The adapter's client over the sandbox, and githubkit's own, for what only a test does."""
    refuse_unless_sandbox(ORG or "unset")
    github = client(TOKEN or "")
    return GithubkitApi(github), github


def refuse_unless_sandbox(org: str) -> None:
    """Stop before deleting anything in an org not named as a sandbox: each helper that deletes
    asks, whatever org it's given."""
    assert "sandbox" in org.lower(), f"{org} isn't named as a sandbox: refusing"


BUSY = (409, 422)  # what GitHub answers a write to a repo another operation is still changing


def once_settled(write: Callable[[], None]) -> None:
    """`write`, tried again while GitHub answers that the repo is busy, as it does moments after
    a repo is made ("A previous repository operation is still in progress"), or renamed or
    archived before it's deleted, until `SETTLES_WITHIN` has passed."""
    deadline = time.monotonic() + SETTLES_WITHIN
    while True:
        try:
            write()
            return
        except ApiError as error:
            if error.status not in BUSY or time.monotonic() > deadline:
                raise
        time.sleep(2)


def retried[T](call: Callable[[], T]) -> T:
    """`call`, tried again while GitHub answers with an error of its own (5xx), as it sometimes
    does deleting a custom property, until `SETTLES_WITHIN` has passed."""
    deadline = time.monotonic() + SETTLES_WITHIN
    while True:
        try:
            return call()
        except RequestFailed as failed:
            if failed.response.status_code < 500 or time.monotonic() > deadline:
                raise
        time.sleep(2)


def eventually[T](read: Callable[[], T], holds: Callable[[T], bool]) -> T:
    """`read` again until what it gives holds, or `SETTLES_WITHIN` has passed."""
    deadline = time.monotonic() + SETTLES_WITHIN
    while not holds(found := read()) and time.monotonic() < deadline:
        time.sleep(1)
    return found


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
